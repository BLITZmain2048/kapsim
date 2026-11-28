"""Documentación interactiva de OpenAPI servida desde el propio loopback."""

import os
from pathlib import Path

from fastapi.responses import FileResponse, HTMLResponse, Response


RUTA_PUBLICA = frozenset({
    '/ayuda-api', '/ayuda-api/interfaz.js', '/ayuda-api/interfaz.css',
    '/ayuda-api/swagger-ui-bundle.js', '/ayuda-api/swagger-ui.css',
})

_CABECERAS = {
    'Cache-Control': 'no-store',
    'Referrer-Policy': 'no-referrer',
    'X-Content-Type-Options': 'nosniff',
    'X-Frame-Options': 'DENY',
    'Content-Security-Policy': (
        "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
        "connect-src 'self'; img-src 'self' data:; base-uri 'none'; "
        "form-action 'none'; frame-ancestors 'none'"
    ),
}

_HTML = """<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>KAPSIM · Documentación interactiva de la API</title>
<link href="/ayuda-api/interfaz.css" rel="stylesheet">
{swagger}
<script src="/ayuda-api/interfaz.js" defer></script>
</head><body>
<main>
<header><p class="marca">KAPSIM · API LOCAL</p>
<h1>Documentación interactiva</h1>
<p>Abre <strong>Herramientas → API</strong> en KAPSIM y copia el token de sesión.</p>
<form id="autorizacion">
<label for="token">Token Bearer</label>
<div class="entrada"><input id="token" type="password" required autocomplete="off" spellcheck="false">
<button type="submit">Autorizar</button></div>
</form>
<p id="conexion" role="status">Introduce el token para cargar OpenAPI y probar las operaciones.</p>
</header>
<div id="operaciones"></div>
</main></body></html>
"""

_CSS = """
:root { color-scheme: light; font: 16px system-ui, sans-serif; color: #1e293b; background: #f0f5f8 }
body { margin: 0 }
main { max-width: 960px; margin: 32px auto; padding: 0 24px }
header { background: white; border: 1px solid #d5e2eb; border-top: 5px solid #0f766e;
  border-radius: 12px; padding: 22px 28px; margin-bottom: 22px }
.marca { color: #0f766e; font-size: .83rem; font-weight: 750; letter-spacing: .12em; margin: 0 }
h1 { color: #102538; margin: 8px 0 }
label { display: block; margin-bottom: 6px; font-weight: 650 }
.entrada { display: flex; gap: 10px; margin-bottom: 12px }
input, textarea { box-sizing: border-box; padding: 9px 11px; border: 1px solid #9eb2c2;
  border-radius: 5px; background: #fcfeff; color: #122b3c; font: inherit; width: 100% }
input { max-width: 420px }
textarea { min-height: 125px; font: .9rem ui-monospace, monospace }
button { padding: 9px 16px; border: 1px solid #0b655e; background: #0f766e; color: white;
  border-radius: 5px; font: inherit; cursor: pointer; font-weight: 650 }
button:disabled { opacity: .5; cursor: default }
details { background: white; border: 1px solid #d5e2eb; border-radius: 8px; margin: 8px 0 }
summary { padding: 10px 12px; cursor: pointer }
.operacion { padding: 10px 16px 16px }
.metodo { padding: 4px 8px; min-width: 3rem; display: inline-block; text-align: center; margin: 0 12px 0 6px;
  border-radius: 4px; color: white; background: #225a80; font: bold .8rem ui-monospace, monospace }
.post { background: #0f766e }
.delete { background: #a23434 }
.titulo { margin-left: 12px; color: #526476 }
pre { overflow: auto; max-height: 420px; padding: 12px; border-radius: 6px;
  color: #203c53; background: #edf3f6; white-space: pre-wrap; overflow-wrap: anywhere }
form p { margin: 10px 0 }
"""

_JS = r"""
'use strict';
const contenedor = document.querySelector('#operaciones');
const conexion = document.querySelector('#conexion');
const formulario = document.querySelector('#autorizacion');

function elemento(tipo, texto, clase) {
  const nodo = document.createElement(tipo);
  if (texto) nodo.textContent = texto;
  if (clase) nodo.className = clase;
  return nodo;
}

function peticion(ruta, token, opciones = {}) {
  return fetch(ruta, {
    ...opciones, credentials: 'omit', cache: 'no-store', redirect: 'error',
    headers: {...opciones.headers, Authorization: 'Bearer ' + token},
  });
}

function campo(form, nombre, tipo, valor, obligatorio) {
  const etiqueta = elemento('label', nombre);
  const entrada = elemento(tipo);
  entrada.required = obligatorio;
  entrada.value = valor ?? '';
  etiqueta.append(entrada);
  form.append(etiqueta);
  return entrada;
}

function agregarOperacion(ruta, verbo, op, token) {
  const seccion = elemento('details');
  const titulo = elemento('summary');
  titulo.append(elemento('span', verbo.toUpperCase(), 'metodo ' + verbo),
                elemento('code', ruta), elemento('span', op.summary, 'titulo'));
  seccion.append(titulo);
  const form = elemento('form', null, 'operacion');
  const parametros = (op.parameters || []).map(p => [
    p, campo(form, p.name, 'input', p.example ?? p.schema?.examples?.[0] ?? p.schema?.default, p.required),
  ]);
  const media = op.requestBody?.content?.['application/json'];
  const cuerpo = media ? campo(form, 'Cuerpo JSON', 'textarea',
    JSON.stringify(media.example || media.schema?.examples?.[0] || {}, null, 2), true) : null;
  const ejecutar = elemento('button', 'Ejecutar');
  ejecutar.type = 'submit';
  const respuesta = elemento('pre');
  respuesta.setAttribute('role', 'status');
  respuesta.hidden = true;
  const salida = elemento('div');
  const resultadoEsperado = op.responses?.['200'] || op.responses?.['202'];
  const ejemplo = resultadoEsperado?.content?.['application/json']?.example;
  if (ejemplo !== undefined) {
    const muestra = elemento('details');
    muestra.append(elemento('summary', 'Ejemplo de respuesta'),
                   elemento('pre', JSON.stringify(ejemplo, null, 2)));
    salida.append(muestra);
  }
  form.append(ejecutar, respuesta, salida);
  seccion.append(form);
  contenedor.append(seccion);
  form.addEventListener('submit', async evento => {
    evento.preventDefault();
    ejecutar.disabled = true;
    respuesta.hidden = false;
    respuesta.textContent = 'Consultando…';
    try {
      const consulta = new URLSearchParams();
      let destino = ruta;
      for (const [p, entrada] of parametros) {
        if (p.in === 'path') destino = destino.replace('{' + p.name + '}', encodeURIComponent(entrada.value));
        if (p.in === 'query' && entrada.value) consulta.set(p.name, entrada.value);
      }
      if ([...consulta].length) destino += '?' + consulta.toString();
      if (cuerpo) JSON.parse(cuerpo.value);
      const res = await peticion(destino, token, {
        method: verbo.toUpperCase(), body: cuerpo?.value,
        headers: cuerpo ? {'Content-Type': 'application/json'} : {},
      });
      const tipo = res.headers.get('Content-Type') || '';
      if (res.ok && tipo.includes('application/octet-stream')) {
        const url = URL.createObjectURL(await res.blob());
        const enlace = elemento('a');
        enlace.href = url;
        enlace.download = 'resultado.npz';
        enlace.click();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
        respuesta.textContent = res.status + ' · resultado.npz';
      } else {
        const datos = tipo.includes('json') ? JSON.stringify(await res.json(), null, 2) : await res.text();
        respuesta.textContent = res.status + '\n' + datos;
      }
    } catch (error) {
      respuesta.textContent = error instanceof SyntaxError ? 'Revisa el cuerpo JSON.' : 'No se pudo completar la petición.';
    } finally {
      ejecutar.disabled = false;
    }
  });
}

formulario.addEventListener('submit', async evento => {
  evento.preventDefault();
  const input = document.querySelector('#token');
  const token = input.value.trim();
  const boton = formulario.querySelector('button');
  boton.disabled = true;
  contenedor.replaceChildren();
  try {
    const res = await peticion('/openapi.json', token);
    if (!res.ok) throw new Error(String(res.status));
    const spec = await res.json();
    input.value = '';
    conexion.textContent = 'Sesión autorizada · OpenAPI ' + spec.openapi;
    if (window.SwaggerUIBundle) {
      const ui = window.SwaggerUIBundle({
        spec, dom_id: '#operaciones', persistAuthorization: false, validatorUrl: null,
        requestInterceptor: req => {
          const destino = new URL(req.url, location.origin);
          if (destino.origin !== location.origin) throw new Error('Origen no autorizado');
          req.headers.Authorization = 'Bearer ' + token;
          return req;
        },
      });
      ui.preauthorizeApiKey('BearerLocal', token);
    } else {
      for (const [ruta, operaciones] of Object.entries(spec.paths)) {
        for (const [verbo, op] of Object.entries(operaciones)) {
          if (['get', 'post', 'delete'].includes(verbo)) agregarOperacion(ruta, verbo, op, token);
        }
      }
    }
  } catch (error) {
    conexion.textContent = error.message === '401'
      ? 'El token no es válido. Copia el token actual desde KAPSIM.'
      : 'No se pudo cargar OpenAPI. Comprueba el estado del servidor.';
  } finally {
    boton.disabled = false;
  }
});
"""


def montar_documentacion(app):
    """Ofrece la entrada del navegador y mantiene /docs y /openapi.json privados."""
    assets = os.environ.get('KAPSIM_SWAGGER_UI')
    archivos = {}
    if assets:
        carpeta = Path(assets)
        archivos = {n: carpeta / n for n in ('swagger-ui-bundle.js', 'swagger-ui.css')}
        if not all(p.is_file() for p in archivos.values()):
            archivos.clear()
    etiquetas = (
        '<link rel="stylesheet" href="/ayuda-api/swagger-ui.css">'
        '<script src="/ayuda-api/swagger-ui-bundle.js" defer></script>'
        if archivos else ''
    )
    contenido = _HTML.replace('{swagger}', etiquetas)

    @app.get('/docs', include_in_schema=False)
    @app.get('/ayuda-api', include_in_schema=False)
    def docs():
        return HTMLResponse(contenido, headers=_CABECERAS)

    @app.get('/ayuda-api/interfaz.css', include_in_schema=False)
    def css():
        return Response(_CSS, media_type='text/css', headers=_CABECERAS)

    @app.get('/ayuda-api/interfaz.js', include_in_schema=False)
    def js():
        return Response(_JS, media_type='application/javascript', headers=_CABECERAS)

    def servir(archivo):
        mime = 'application/javascript' if archivo.suffix == '.js' else 'text/css'

        def cargar():
            return FileResponse(archivo, media_type=mime, headers=_CABECERAS)
        return cargar

    for nombre, recurso in archivos.items():
        app.add_api_route('/ayuda-api/' + nombre, servir(recurso), include_in_schema=False)
