多台機器
========

單一程序能送出的請求有限。分散式測試中，*master* 會告訴多個 *worker* 要執行多少使用者，並收集它們的測量結果。每個處理器
核心啟動一個 worker，可以在同一台或多台機器上。

共用一份動作檔
--------------

所有機器都執行同一份動作檔，由環境變數指定各自的角色：

.. code-block:: json

    {"load_density": [
      ["LD_start_test", {
        "engine": "asyncio",
        "user_detail_dict": {"user": "http_user", "host": "https://api.example.com"},
        "user_count": 1000, "spawn_rate": 50, "test_time": 600,
        "distributed_records": true,
        "tasks": [{"method": "get", "request_url": "/products"}]
      }],
      ["LD_generate_html_report", {"html_name": "load"}],
      ["LD_assert_sla", {"rules": [{"type": "failure_rate", "value": 0.01}]}]
    ]}

.. code-block:: bash

    # on the master
    export LOAD_DENSITY_CLUSTER_TOKEN=...
    LOAD_DENSITY_RUNNER_MODE=master LOAD_DENSITY_EXPECTED_WORKERS=2 loaddensity run load.json

    # on every worker
    export LOAD_DENSITY_CLUSTER_TOKEN=...
    LOAD_DENSITY_RUNNER_MODE=worker LOAD_DENSITY_MASTER_HOST=10.0.0.10 loaddensity run load.json

1000 位使用者是總數。只有 master 擁有全部紀錄，因此 worker 會略過最後一個測試之後的命令。

.. list-table::
   :header-rows: 1
   :widths: 42 58

   * - 變數
     - 意義
   * - ``LOAD_DENSITY_RUNNER_MODE``
     - ``master`` 或 ``worker``。只有設定它時，以下變數才有作用。``local`` 則在單一程序中執行。
   * - ``LOAD_DENSITY_EXPECTED_WORKERS``
     - master 要等待多少個 worker
   * - ``LOAD_DENSITY_MASTER_HOST``
     - worker 要到哪裡找 master
   * - ``LOAD_DENSITY_MASTER_PORT``
     - master 的連接埠，預設 5557，請在防火牆開放。
   * - ``LOAD_DENSITY_CLUSTER_TOKEN``
     - 所有機器共用的密鑰。使用 asyncio 引擎且要透過網路連到 master 時必須設定。

機器之間的流量沒有加密，請使用私有網路或加密通道。

選項
----

除了環境變數，``LD_start_test`` 與 ``start_test`` 也接受相同的設定：``runner_mode``、``expected_workers``；worker 使用
``master_host`` 與 ``master_port``；master 使用 ``master_bind_host`` 與 ``master_bind_port``；以及 ``cluster_token``。
以下設定只能以選項指定：

.. list-table::
   :header-rows: 1
   :widths: 30 15 55

   * - 選項
     - 預設
     - 意義
   * - ``distributed_records``
     - false
     - Locust：worker 將每筆紀錄送給 master。所有機器都要設定，否則 master 的報告與 SLA 規則看不到任何請求。asyncio
       引擎一律會傳送。
   * - ``worker_startup_timeout``
     - 60
     - 等待 worker 到齊或等待 master 的秒數
   * - ``worker_startup_policy``
     - ``fail``
     - ``degraded`` 允許較少的 worker，但至少要有一個
   * - ``worker_heartbeat_interval``、``worker_lost_timeout``
     - 5、15
     - 兩次回報之間的秒數，以及多久沒有回報就視為失聯。所有機器請使用相同數值。
   * - ``worker_id``
     - 主機名稱
     - asyncio：worker 在結果中的名稱

worker 失聯時
-------------

它的使用者會在其他 worker 上重新開始。最後一個 worker 失聯時，測試會以錯誤結束。master 上 ``start_test`` 的結果包含
``distributed_health``，說明是否缺少 worker，以及缺少哪些。

在 asyncio 引擎上，連線中斷的 worker 會以原名稱重新加入，並重送 master 尚未確認的紀錄；master 每筆只計算一次。被強制結束
的 worker 尚未送出的紀錄會遺失，``missing_records`` 則表示其他 worker 有多少筆未能送達。

各 worker 獨立進行的部分
------------------------

* CSV 檔與資料庫的資料列：每個 worker 都從第一列開始。
* ``throttle`` 上限：兩個 worker 會送出兩倍的速率。
* 指標匯出：請在 worker 上啟動，而不是 master。
* 負載形狀 ``arrival_rate`` 只能在單一程序中執行。
* Locust 的網頁介面只在 master 上提供。

Kubernetes
----------

專案沒有發布映像檔，請自行建置並加入需要的額外套件：

.. code-block:: bash

    docker build -t registry.example.com/loaddensity:1 --build-arg EXTRAS=redis,metrics \
        -f deploy/image/Dockerfile .
    docker push registry.example.com/loaddensity:1
    kubectl create secret generic load-environment \
        --from-literal=LOAD_DENSITY_CLUSTER_TOKEN="$(openssl rand -hex 32)"

Helm chart 會以 Job 啟動 master 與 worker，每次 upgrade 都是一次新的測試。

.. code-block:: bash

    helm install load deploy/helm/loaddensity \
        --set image.repository=registry.example.com/loaddensity --set image.tag=1 \
        --set workers.replicas=4 --set secret=load-environment \
        --set-file action=load.json --wait --wait-for-jobs --timeout 20m

測試或任何規則失敗時，指令也會失敗。``reportsClaim`` 指定保存報告的 PersistentVolumeClaim。所有設定的說明見
``values.yaml``。

``deploy/k8s-operator`` 提供 operator，適合將測試當成資源管理的叢集。``example.yaml`` 是 ``LoadTest`` 的範例，
``kubectl get loadtests`` 會顯示測試結果。``deploy/terraform`` 可安裝上述 chart。

雲端服務
--------

以下函式會以你的映像檔啟動容器作為 worker。請傳入上述環境變數，並讓 master 在容器連得到的地方執行。

.. code-block:: python

    from je_load_density import launch_fargate_workers

    launch_fargate_workers(
        cluster="load", task_definition="loaddensity-worker:3", workers=8,
        subnets=["subnet-0123"], security_groups=["sg-0123"], region_name="eu-central-1",
        overrides_env={"LOAD_DENSITY_RUNNER_MODE": "worker", "LOAD_DENSITY_MASTER_HOST": "10.0.0.10"},
    )

.. list-table::
   :header-rows: 1
   :widths: 35 15 50

   * - 函式
     - 額外套件
     - 啟動內容
   * - ``launch_fargate_workers``
     - ``aws``
     - AWS Fargate 上的 task
   * - ``launch_aci_workers``
     - ``azure``
     - Azure Container Instances 上的容器群組
   * - ``run_cloud_run_job``
     - ``gcp``
     - 已部署的 Cloud Run job 的 task。環境變數以 ``container_overrides`` 設定。
   * - ``invoke_lambda_workers``
     - ``aws``
     - 以 ``lambda_worker_handler`` 為處理函式的 AWS Lambda。每個函式各自執行測試並傳回摘要，沒有 master。

這些函式只會啟動每個容器一次，也不會移除任何資源。部分容器無法啟動時，
``je_load_density.cloud.CloudLaunchError`` 會列出已啟動的項目。
