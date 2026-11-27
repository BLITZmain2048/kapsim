"""Ejemplos breves para copiar sin incluir el token en el portapapeles."""

import os
import shlex


def ejemplo(lenguaje, archivo):
    ruta = str(archivo)
    literal = "'" + ruta.replace("'", "''") + "'"
    if lenguaje == 'Python':
        return (
            'from kapsim.cliente import Cliente\n\n'
            f'with Cliente(sesion={ruta!r}) as api:\n'
            "    print(api.info())\n"
        )
    if lenguaje == 'MATLAB':
        return (
            f's = jsondecode(fileread({literal}));\n'
            "op = weboptions('HeaderFields', {'Authorization', ['Bearer ' s.token]});\n"
            "disp(webread([s.url '/v1/info'], op));\n"
        )
    if lenguaje == 'curl' and os.name != 'nt':
        return (
            f'sesion={shlex.quote(ruta)}\n'
            'url=$(python3 -c \'import json,sys; print(json.load(open(sys.argv[1]))["url"])\' "$sesion")\n'
            'token=$(python3 -c \'import json,sys; print(json.load(open(sys.argv[1]))["token"])\' "$sesion")\n'
            'curl --noproxy "*" -H "Authorization: Bearer $token" "$url/v1/info"\n'
        )
    cabecera = f'$s = Get-Content -LiteralPath {literal} -Raw | ConvertFrom-Json\n'
    if lenguaje == 'curl':
        return cabecera + 'curl.exe --noproxy "*" -H "Authorization: Bearer $($s.token)" "$($s.url)/v1/info"\n'
    return (
        cabecera + '$h = @{ Authorization = "Bearer $($s.token)" }\n'
        'Invoke-RestMethod -Uri "$($s.url)/v1/info" -Headers $h\n'
    )
