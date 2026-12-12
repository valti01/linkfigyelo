{{- define "lf.labels" -}}
app.kubernetes.io/part-of: linkfigyelo
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/version: {{ .Values.image.tag | quote }}
{{- end }}

{{- define "lf.image" -}}
{{ .Values.image.repository }}:{{ .Values.image.tag }}
{{- end }}

{{- define "lf.appEnv" -}}
- name: DB_PASSWORD
  valueFrom:
    secretKeyRef:
      name: {{ .Values.dbSecretName }}
      key: password
- name: DATABASE_URL
  value: postgresql://linkfigyelo:$(DB_PASSWORD)@{{ .Release.Name }}-postgres:5432/linkfigyelo
- name: APP_VERSION
  value: {{ .Values.image.tag | quote }}
{{- end }}

{{- define "lf.securityContext" -}}
securityContext:
  runAsNonRoot: true
  allowPrivilegeEscalation: false
  readOnlyRootFilesystem: true
  capabilities:
    drop: ["ALL"]
{{- end }}
