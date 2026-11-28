#!/usr/bin/env sh
# Desde la carpeta de trabajo, después de iniciar KAPSIM. Requiere Python 3.
set -eu
perfil=${KAPSIM_SESION:-${1:-datos_api/.perfil/sesion.json}}
url=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["url"])' "$perfil")
token=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["token"])' "$perfil")
case "$url" in
    http://127.0.0.1:[0-9][0-9][0-9][0-9]|http://127.0.0.1:[0-9][0-9][0-9][0-9][0-9]) ;;
    *) printf '%s\n' 'La sesión debe usar http://127.0.0.1:puerto.' >&2; exit 1 ;;
esac
curl --noproxy '*' --fail-with-body --silent --show-error \
    -H "Authorization: Bearer $token" "$url/v1/info"
printf '\n'
