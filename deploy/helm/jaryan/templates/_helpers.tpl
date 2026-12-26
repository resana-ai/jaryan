{{/*
Expand the name of the chart.
*/}}
{{- define "jaryan.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Create a default fully qualified app name.
*/}}
{{- define "jaryan.fullname" -}}
{{- if .Values.fullnameOverride }}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- $name := default .Chart.Name .Values.nameOverride }}
{{- if contains $name .Release.Name }}
{{- .Release.Name | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- printf "%s-%s" .Release.Name $name | trunc 63 | trimSuffix "-" }}
{{- end }}
{{- end }}
{{- end }}

{{/*
Create chart name and version as used by the chart label.
*/}}
{{- define "jaryan.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Common resana-service labels
*/}}
{{- define "resana-service.labels" -}}
helm.sh/chart: {{ include "jaryan.chart" . }}
{{ include "resana-service.selectorLabels" . }}
{{- if .Chart.AppVersion }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{/*
Selector labels
*/}}
{{- define "resana-service.selectorLabels" -}}
app.kubernetes.io/name: {{ default .Chart.Name .Values.nameOverride }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}

{{/*
Aliases for chart compatibility
*/}}
{{- define "jaryan.labels" -}}
{{- include "resana-service.labels" . }}
{{- end }}

{{- define "jaryan.selectorLabels" -}}
{{- include "resana-service.selectorLabels" . }}
{{- end }}

{{/* Rules shared by the network policies of the database and its pooler */}}
{{- define "jaryan.dns" -}}
- to:
    - namespaceSelector: {}
      podSelector:
        matchLabels:
          k8s-app: kube-dns
  ports:
    - protocol: UDP
      port: 53
    - protocol: TCP
      port: 53
{{- end }}

{{- define "jaryan.fromOperators" -}}
- from:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: {{ .Values.postgres.operatorNamespace | default "cnpg-system" }}
  ports:
    - protocol: TCP
      port: 5432
    - protocol: TCP
      port: 8000
- from:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: monitoring
  ports:
    - protocol: TCP
      port: 9187
    - protocol: TCP
      port: 9127
{{- end }}

{{- define "jaryan.databaseEgress" -}}
- to:
    - podSelector:
        matchLabels:
          cnpg.io/cluster: {{ .Release.Name }}-pg
  ports:
    - protocol: TCP
      port: 5432
    - protocol: TCP
      port: 8000
# the Kubernetes API, which the instances ask who is primary, and the object store of the backups
- ports:
    - protocol: TCP
      port: 443
    - protocol: TCP
      port: 6443
{{ include "jaryan.dns" . }}
{{- end }}

{{/* Image pins use the actual image name, including shared API images. */}}
{{- define "jaryan.workloadImage" -}}
{{- $cfg := .root.Values.image -}}
{{- $repo := default (printf "%s/%s/%s" $cfg.registry $cfg.repository .leaf) .repository -}}
{{- $digest := get ($cfg.digests | default dict) .leaf -}}
{{- if $digest -}}
{{- if not (regexMatch "^sha256:[0-9a-f]{64}$" $digest) -}}
{{- fail (printf "image.digests.%s must be a lowercase sha256 digest" .leaf) -}}
{{- end -}}
{{- printf "%s@%s" $repo $digest -}}
{{- else if $cfg.requireDigests -}}
{{- fail (printf "image.digests.%s is required when image.requireDigests is true" .leaf) -}}
{{- else -}}
{{- printf "%s:%s" $repo (.tag | default $cfg.tag | default .root.Chart.AppVersion) -}}
{{- end -}}
{{- end -}}
