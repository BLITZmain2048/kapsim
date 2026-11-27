"""API local autenticada. Importar este módulo no carga la DLL ni Qt."""
from pathlib import Path
import io,logging
from contextlib import asynccontextmanager
import secrets,json,asyncio,io,csv,os,re,subprocess,itertools
import numpy as np
from fastapi import FastAPI,Request,HTTPException,WebSocket,WebSocketDisconnect
from fastapi.responses import Response,HTMLResponse
from . import Gestor,decimar,TERMINALES
from ..modelo import Modelo,abrir
from ..modelo.documento import Documento,validar
from ..catalogo import CATALOGO

class SeguridadLocal:
    """Filtro ASGI de Host, Origin, token y tamaño, también para WebSocket."""
    def __init__(self,app,token,max_bytes):self.app,self.token,self.max_bytes=app,token,max_bytes
    async def __call__(self,scope,receive,send):
        if scope['type'] not in ('http','websocket'):return await self.app(scope,receive,send)
        cab={k.decode('latin1').lower():v.decode('latin1') for k,v in scope.get('headers',[])}
        host=cab.get('host','').lower();bueno=re.fullmatch(r'(127\.0\.0\.1|localhost)(?::[0-9]{1,5})?',host)
        origen=cab.get('origin')
        codigo=400 if not bueno else 403 if origen and origen not in ('http://'+host,'https://'+host) else 401 if not secrets.compare_digest(cab.get('authorization',''),'Bearer '+self.token) else 0
        if codigo:
            if scope['type']=='websocket':return await send({'type':'websocket.close','code':1008,'reason':'Acceso local no autorizado'})
            return await Response('Acceso local no autorizado',codigo,headers={'WWW-Authenticate':'Bearer'} if codigo==401 else {})(scope,receive,send)
        if scope['type']=='http':
            try:largo=int(cab.get('content-length','0'))
            except ValueError:largo=self.max_bytes+1
            if largo>self.max_bytes:return await Response('Documento demasiado grande',413)(scope,receive,send)
            cuerpo=bytearray()
            while True:
                m=await receive()
                if m['type']=='http.disconnect':return
                cuerpo.extend(m.get('body',b''))
                if len(cuerpo)>self.max_bytes:return await Response('Documento demasiado grande',413)(scope,receive,send)
                if not m.get('more_body',False):break
            entregado=False
            async def recibir():
                nonlocal entregado
                if not entregado:entregado=True;return {'type':'http.request','body':bytes(cuerpo),'more_body':False}
                return await receive()
            return await self.app(scope,recibir,send)
        return await self.app(scope,receive,send)

def guardar_token(directorio,token):
    """Guarda el token en el perfil local dentro del directorio autorizado.

    Windows: elimina herencia y concede acceso al usuario actual. No escribe
    fuera del proyecto, incluso cuando el perfil de Windows está en otra carpeta.
    """
    raiz=Path(directorio).resolve();perfil=raiz/'.perfil'
    if perfil.is_symlink():raise ValueError('El perfil no puede ser un enlace')
    perfil.mkdir(parents=True,exist_ok=True)
    archivo=perfil/'sesion.json'
    if archivo.is_symlink():raise ValueError('El token no puede ser un enlace')
    fd=os.open(archivo,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
    os.close(fd)
    if os.name=='nt':
        identidad=subprocess.check_output(['whoami','/user','/fo','csv','/nh'],text=True,errors='replace')
        sid=re.search(r'S-1-[0-9]+(?:-[0-9]+)+',identidad)
        if not sid:archivo.unlink();raise RuntimeError('No se pudo determinar la identidad del proceso')
        usuario='*'+sid.group()
        limpiar=subprocess.run(['icacls',str(archivo),'/reset'],capture_output=True)
        if limpiar.returncode:archivo.unlink();raise RuntimeError('No se pudo restablecer el ACL del token')
        r=subprocess.run(['icacls',str(archivo),'/inheritance:r','/grant:r',usuario+':(F)'],capture_output=True)
        if r.returncode:archivo.unlink();raise RuntimeError('No se pudo restringir el archivo del token')
    else:archivo.chmod(0o600)
    archivo.write_text(json.dumps({'token':token}),encoding='utf-8')
    return archivo

def crear_app(directorio,*,token=None,simultaneas=2,max_cola=32,max_duracion=300,max_bytes=1024*1024,ejemplos=None):
    """Construye una aplicación local con límites explícitos y token por sesión."""
    raiz=Path(directorio).resolve();raiz.mkdir(parents=True,exist_ok=True);token=token or secrets.token_urlsafe(32)
    empaquetados=Path(__file__).resolve().parents[1]/'ejemplos'
    carpeta_ejemplos=Path(ejemplos or (empaquetados if empaquetados.is_dir() else Path(__file__).resolve().parents[3]/'examples'))
    gestor=Gestor(raiz/'simulaciones',simultaneas,max_cola,max_duracion)
    @asynccontextmanager
    async def vida(app):
        yield
        gestor.cerrar()
    app=FastAPI(title='KAPSIM local',version='1',docs_url=None,redoc_url=None,lifespan=vida)
    app.state.token=token;app.state.gestor=gestor
    original_openapi=app.openapi
    def especificacion():
        d=original_openapi();d.setdefault('components',{}).setdefault('securitySchemes',{})['BearerLocal']={'type':'http','scheme':'bearer','description':'Token aleatorio de esta sesión local'}
        d['security']=[{'BearerLocal':[]}];return d
    app.openapi=especificacion
    app.add_middleware(SeguridadLocal,token=token,max_bytes=max_bytes)
    def ruta_segura(nombre):
        if not isinstance(nombre,str) or not nombre or Path(nombre).is_absolute() or re.match(r'^[A-Za-z]:',nombre) or '..' in nombre.replace('\\','/').split('/'):raise HTTPException(400,'Ruta fuera del directorio de trabajo')
        if any(parte.split('.')[0].upper() in {'CON','PRN','AUX','NUL',*[f'COM{i}' for i in range(1,10)],*[f'LPT{i}' for i in range(1,10)]} for parte in Path(nombre).parts):raise HTTPException(400,'Nombre de archivo reservado')
        p=(raiz/nombre).resolve()
        if not p.is_relative_to(raiz):raise HTTPException(400,'Ruta fuera del directorio de trabajo')
        if p.suffix!='.kapsim':raise HTTPException(400,'Se requiere documento .kapsim')
        return p
    def documento(body):
        if not isinstance(body,dict):raise ValueError('Se esperaba objeto JSON')
        if ('documento' in body)==('archivo' in body):raise ValueError('Indique documento o archivo, exactamente uno')
        if 'documento' in body:m=Modelo(Documento.desde_dict(body['documento']))
        else:
            try:p=ruta_segura(body['archivo']);m=abrir(p)
            except OSError as e:
                with (raiz/'errores_archivo.log').open('a',encoding='utf-8') as f:f.write(repr(e)+'\n')
                raise ValueError('archivo '+str(body['archivo'])[:128]+': no se pudo abrir el documento') from None
        cambios=body.get('parametros',{})
        if not isinstance(cambios,dict) or len(cambios)>128:raise ValueError('Sobrescrituras inválidas')
        for k,v in cambios.items():m.parametro(k,v)
        m.validar();return m
    def estado(id):
        try:return gestor.estado(id)
        except KeyError:raise HTTPException(404,'Simulación inexistente')
    @app.get('/v1/info')
    def info():
        from .. import __version__
        return {'producto':'KAPSIM','version':__version__,'formato_documento':2,'limites':{'simultaneas':simultaneas,'max_cola':max_cola,'segundos':max_duracion,'bytes':max_bytes}}
    @app.get('/v1/catalogo')
    def catalogo():return [d.a_dict() for d in CATALOGO.values()]
    @app.post('/v1/validar')
    def comprobar(body:dict):
        try:
            d=Documento.desde_dict(body.get('documento',body));ps,ns,_=validar(d)
            return {'valido':True,'componentes':len(ps),'nodos':[{k:n[k] for k in ('nombre','dominio','referencia')} for n in ns]}
        except (ValueError,TypeError,KeyError,AttributeError,RecursionError) as e:raise HTTPException(422,str(e))
    @app.post('/v1/simulaciones',status_code=202)
    def crear(body:dict):
        try:
            m=documento(body);id=gestor.crear(m.documento,body.get('tiempo_limite',min(120,max_duracion)));return estado(id)
        except (ValueError,TypeError,KeyError,AttributeError,FileNotFoundError) as e:raise HTTPException(422,str(e))
    @app.get('/v1/simulaciones/{id}')
    def consultar(id:str):return estado(id)
    @app.post('/v1/simulaciones/{id}/cancelar')
    @app.delete('/v1/simulaciones/{id}')
    def cancelar(id:str):estado(id);return gestor.cancelar(id)
    @app.get('/v1/simulaciones/{id}/resultados')
    def resultados(id:str,formato:str='json',senales:str='',puntos:int=2000):
        estado(id)
        try:
            r=gestor.resultado(id);seleccion=senales.split(',') if senales else None
            if puntos:r=decimar(r,seleccion,puntos)
            elif seleccion:
                if len(seleccion)>64:raise ValueError('Máximo 64 señales')
                from ..resultado import Resultado
                ns=['t']+[s for s in seleccion if s!='t'];r=Resultado(datos=np.column_stack([r[s] for s in ns]),nombres=ns,unidades=r.unidades,eventos=r.eventos)
            if formato=='json':return {'senales':r.nombres,'unidades':r.unidades,'datos':r.datos.tolist(),'eventos':r.eventos}
            if formato=='json':
                return {'senales':list(r.nombres),'unidades':r.unidades,'datos':r.datos.tolist(),'eventos':r.eventos}
            if formato=='csv':
                f=io.StringIO();w=csv.writer(f);w.writerow(r.nombres);w.writerows(r.datos);return Response(f.getvalue(),media_type='text/csv')
            if formato=='npz':
                f=io.BytesIO();np.savez_compressed(f,datos=r.datos,nombres=np.asarray(r.nombres),unidades=json.dumps(r.unidades),eventos=json.dumps(r.eventos));return Response(f.getvalue(),media_type='application/octet-stream')
            raise ValueError('Formato no admitido')
        except (ValueError,KeyError) as e:raise HTTPException(409,str(e))
    @app.post('/v1/barridos',status_code=202)
    def barridos(body:dict):
        try:
            m=documento(body);p=body.get('barrido',{})
            if not isinstance(p,dict) or not p or len(p)>8 or any(not isinstance(v,list) or len(v)>64 for v in p.values()):raise ValueError('Barrido inválido')
            n=1
            for v in p.values():n*=len(v)
            if not 1<=n<=min(64,max_cola):raise ValueError('Barrido excede la cola permitida')
            # Validar todos antes de enviar el primero.
            docs=[]
            for valores in itertools.product(*p.values()):
                mm=Modelo(Documento.desde_dict(m.documento.a_dict()))
                for k,v in zip(p,valores):mm.parametro(k,v)
                mm.validar();docs.append(mm.documento)
            return {'ids':gestor.crear_lote(docs,body.get('tiempo_limite',min(120,max_duracion)))}
        except (ValueError,KeyError,TypeError) as e:raise HTTPException(422,str(e))
    def lista_ejemplos():return {p.stem:p for p in carpeta_ejemplos.glob('*.kapsim')}
    @app.get('/v1/ejemplos')
    def ejemplos_lista():return sorted(lista_ejemplos())
    @app.get('/v1/ejemplos/{nombre}')
    def ejemplo(nombre:str):
        p=lista_ejemplos().get(nombre)
        if not p:raise HTTPException(404,'Ejemplo inexistente')
        return Documento.cargar(p).a_dict()
    @app.websocket('/v1/simulaciones/{id}/ws')
    async def progreso(ws:WebSocket,id:str):
        try:estado(id)
        except HTTPException:await ws.close(code=1008);return
        await ws.accept();cursor=0
        cursor=0
        try:
            while True:
                s=estado(id);await ws.send_json({'tipo':'progreso',**{k:v for k,v in s.items() if k not in ('muestras','senales')}})
                bloque,siguiente=gestor.parcial(id,cursor,max_filas=2048);cursor=siguiente
                if bloque is not None:await ws.send_json({'tipo':'muestras','senales':bloque.nombres,'datos':bloque.datos.tolist(),'desde_fila':cursor-len(bloque.t)})
                if s['estado'] in TERMINALES and cursor>=s.get('filas_disponibles',0):break
                await asyncio.sleep(.1)
            await ws.close()
        except (WebSocketDisconnect,RuntimeError):pass
    @app.get('/docs',include_in_schema=False)
    def docs():
        # OpenAPI local sin recursos CDN ni solicitudes externas.
        contenido=json.dumps(app.openapi(),ensure_ascii=False,indent=2).replace('&','&amp;').replace('<','&lt;').replace('>','&gt;')
        return HTMLResponse('<!doctype html><html lang="es"><meta charset="utf-8"><title>KAPSIM OpenAPI</title><h1>API local /v1</h1><p>Authorization: Bearer &lt;token de sesión&gt;</p><pre>'+contenido+'</pre></html>')
    return app
