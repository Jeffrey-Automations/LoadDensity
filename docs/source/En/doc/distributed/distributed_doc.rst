Several machines
================

One process can only send so many requests. In a distributed test a *master* tells several *workers* how many users to
run and collects what they measured. Start one worker per processor core, on one or on several machines.

One action file for all
-----------------------

All machines run the same action file. The environment gives each its role:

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

The 1000 users are the total. A worker leaves out the commands after the last test, because only the master has all
records.

.. list-table::
   :header-rows: 1
   :widths: 42 58

   * - Variable
     - Meaning
   * - ``LOAD_DENSITY_RUNNER_MODE``
     - ``master`` or ``worker``. The others below count only when it is set. ``local`` runs everything in one process.
   * - ``LOAD_DENSITY_EXPECTED_WORKERS``
     - How many workers the master waits for
   * - ``LOAD_DENSITY_MASTER_HOST``
     - Where a worker finds the master
   * - ``LOAD_DENSITY_MASTER_PORT``
     - Port of the master, default 5557. Open it in the firewall.
   * - ``LOAD_DENSITY_CLUSTER_TOKEN``
     - Secret that all machines share. The asyncio engine needs it as soon as the master is reached over a network.

The traffic between them is not encrypted, so use a private network or a tunnel.

Options
-------

Instead of the environment, ``LD_start_test`` and ``start_test`` take the same settings as ``runner_mode``,
``expected_workers``, ``master_host`` and ``master_port`` for a worker, ``master_bind_host`` and ``master_bind_port`` for
the master, and ``cluster_token``. These exist only as options:

.. list-table::
   :header-rows: 1
   :widths: 30 15 55

   * - Option
     - Default
     - Meaning
   * - ``distributed_records``
     - false
     - Locust: workers send every record to the master. Set it for all machines, or the master's reports and SLA rules
       see no requests. The asyncio engine always sends them.
   * - ``worker_startup_timeout``
     - 60
     - Seconds to wait for the expected workers, or for the master
   * - ``worker_startup_policy``
     - ``fail``
     - ``degraded`` starts with fewer workers, but at least one
   * - ``worker_heartbeat_interval``, ``worker_lost_timeout``
     - 5, 15
     - Seconds between two signs of life, and without one until a worker counts as lost. Use the same values everywhere.
   * - ``worker_id``
     - host name
     - asyncio: name of the worker in results

When a worker is lost
---------------------

Its users start again on the others. When the last worker is lost the test ends with an error. The result of
``start_test`` on a master has the entry ``distributed_health``. It says whether workers were missing, and which.

On the asyncio engine a worker whose connection broke comes back under its name and sends again what the master did not
confirm; the master counts every record once. Records that a killed worker had not sent are lost, and
``missing_records`` tells how many the others could not deliver.

What each worker does on its own
--------------------------------

* Rows of CSV files and databases: every worker starts at the first row.
* ``throttle`` limits: two workers send twice the rate.
* Metrics exporters: start them on the workers, not on the master.
* The shape ``arrival_rate`` runs in one process only.
* Locust's web page exists only on the master.

Kubernetes
----------

No image is published, so build one with the extras you need:

.. code-block:: bash

    docker build -t registry.example.com/loaddensity:1 --build-arg EXTRAS=redis,metrics \
        -f deploy/image/Dockerfile .
    docker push registry.example.com/loaddensity:1
    kubectl create secret generic load-environment \
        --from-literal=LOAD_DENSITY_CLUSTER_TOKEN="$(openssl rand -hex 32)"

The Helm chart starts the master and the workers as Jobs. Every upgrade is a new test.

.. code-block:: bash

    helm install load deploy/helm/loaddensity \
        --set image.repository=registry.example.com/loaddensity --set image.tag=1 \
        --set workers.replicas=4 --set secret=load-environment \
        --set-file action=load.json --wait --wait-for-jobs --timeout 20m

The command fails when the test or one of its rules fails. ``reportsClaim`` names a PersistentVolumeClaim that keeps the
reports. ``values.yaml`` describes all settings.

``deploy/k8s-operator`` holds an operator for clusters where tests are resources of their own. ``example.yaml`` shows a
``LoadTest``, and ``kubectl get loadtests`` shows how it ended. ``deploy/terraform`` installs the chart.

Cloud services
--------------

These functions start containers of your image as workers. Give them the variables from above; the master runs where
the containers can reach it.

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

   * - Function
     - Extra
     - Starts
   * - ``launch_fargate_workers``
     - ``aws``
     - Tasks on AWS Fargate
   * - ``launch_aci_workers``
     - ``azure``
     - Container groups on Azure Container Instances
   * - ``run_cloud_run_job``
     - ``gcp``
     - Tasks of a deployed Cloud Run job. Set the variables with ``container_overrides``.
   * - ``invoke_lambda_workers``
     - ``aws``
     - AWS Lambda functions whose handler is ``lambda_worker_handler``. Each runs a test of its own and returns its
       summary; there is no master.

They start each container once and do not remove anything. When some could not be started,
``je_load_density.cloud.CloudLaunchError`` lists the ones that were.
