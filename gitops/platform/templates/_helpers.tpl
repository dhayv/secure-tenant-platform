{{- define "platform.release" -}}
{{- $release := .Files.Get "release.json" | fromJson -}}
{{- if $release.Error -}}
{{- fail "release.json must contain valid JSON" -}}
{{- end -}}
{{- if $release -}}
{{- if not (regexMatch "^[a-f0-9]{40}$" (required "release.json requires sourceCommit" $release.sourceCommit)) -}}
{{- fail "release.json sourceCommit must be a full Git SHA" -}}
{{- end -}}
{{- if not (regexMatch "^sha256:[a-f0-9]{64}$" (required "release.json requires imageDigest" $release.imageDigest)) -}}
{{- fail "release.json imageDigest must be a sha256 digest" -}}
{{- end -}}
{{- $_ := required "release.json requires imageRepository" $release.imageRepository -}}
{{- with $release.modelDigest -}}
{{- if not (regexMatch "^sha256:[a-f0-9]{64}$" .) -}}
{{- fail "release.json modelDigest must be a sha256 digest" -}}
{{- end -}}
{{- end -}}
{{- end -}}
{{- $release | toJson -}}
{{- end -}}
