{{- /* Every upgrade is a new test, so the names and labels carry the revision. */ -}}
{{- define "loaddensity.labels" -}}
app.kubernetes.io/name: loaddensity
app.kubernetes.io/instance: {{ .root.Release.Name }}
loaddensity/run: {{ .root.Release.Revision | quote }}
role: {{ .role }}
{{- end }}

{{- /* The Job of one role: a dict with root, role, pods and resources. */ -}}
{{- define "loaddensity.job" -}}
{{- $values := .root.Values -}}
apiVersion: batch/v1
kind: Job
metadata:
  name: {{ .root.Release.Name }}-{{ .role }}-{{ .root.Release.Revision }}
  labels: {{- include "loaddensity.labels" . | nindent 4 }}
spec:
  parallelism: {{ .pods }}
  completions: {{ .pods }}
  # A test that failed is a result; running it again would hide it.
  backoffLimit: 0
  template:
    metadata:
      labels: {{- include "loaddensity.labels" . | nindent 8 }}
    spec:
      restartPolicy: Never
      # The pods never call the Kubernetes API, so they get no service-account token.
      automountServiceAccountToken: false
      enableServiceLinks: false
      securityContext:
        fsGroup: 10001
      containers:
        - name: {{ .role }}
          image: "{{ required "Set image.repository to an image built with deploy/image/Dockerfile" $values.image.repository }}:{{ $values.image.tag }}"
          imagePullPolicy: {{ $values.image.pullPolicy }}
          args: ["loaddensity", "run", "/etc/loaddensity/action.json"]
          workingDir: /work
          env:
            # The root file system is read-only.
            - name: HOME
              value: /work
            - name: TMPDIR
              value: /work
            - name: LOAD_DENSITY_RUNNER_MODE
              value: {{ .role }}
            - name: LOAD_DENSITY_MASTER_HOST
              value: {{ .root.Release.Name }}-master
            - name: LOAD_DENSITY_MASTER_PORT
              value: {{ $values.port | quote }}
            - name: LOAD_DENSITY_EXPECTED_WORKERS
              value: {{ $values.workers.replicas | quote }}
          {{- with $values.secret }}
          envFrom:
            - secretRef:
                name: {{ . }}
          {{- end }}
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
            seccompProfile:
              type: RuntimeDefault
          resources: {{- toYaml .resources | nindent 12 }}
          volumeMounts:
            - name: action
              mountPath: /etc/loaddensity
              readOnly: true
            - name: work
              mountPath: /work
      volumes:
        - name: action
          configMap:
            name: {{ $values.existingConfigMap | default (printf "%s-action-%d" .root.Release.Name .root.Release.Revision) }}
        - name: work
          {{- if and $values.reportsClaim (eq .role "master") }}
          persistentVolumeClaim:
            claimName: {{ $values.reportsClaim }}
          {{- else }}
          emptyDir: {}
          {{- end }}
{{- end }}
