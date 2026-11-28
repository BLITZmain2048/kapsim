function r = kapsim_simular(archivoSesion)
%KAPSIM_SIMULAR Simula el buck de KAPSIM y descarga t y v:out.
%   r = kapsim_simular() busca el perfil local desde el directorio actual.
%   r = kapsim_simular(ruta) usa un archivo .perfil/sesion.json concreto.

if nargin < 1 || strlength(string(archivoSesion)) == 0
    archivoSesion = getenv('KAPSIM_SESION');
    if isempty(archivoSesion)
        carpeta = pwd;
        while true
            candidatos = {fullfile(carpeta, '.perfil', 'sesion.json'), ...
                          fullfile(carpeta, 'datos_api', '.perfil', 'sesion.json')};
            existe = cellfun(@isfile, candidatos);
            if any(existe)
                archivoSesion = candidatos{find(existe, 1)};
                break
            end
            padre = fileparts(carpeta);
            if isempty(padre) || strcmp(padre, carpeta)
                error('KAPSIM:Sesion', 'Inicia la API de KAPSIM o indica KAPSIM_SESION.');
            end
            carpeta = padre;
        end
    end
end

sesion = jsondecode(fileread(archivoSesion));
if isempty(regexp(sesion.url, '^http://127\.0\.0\.1:[0-9]{4,5}$', 'once'))
    error('KAPSIM:Sesion', 'La sesión debe usar http://127.0.0.1:puerto.');
end
cabecera = {'Authorization', ['Bearer ' sesion.token]};
op = weboptions('HeaderFields', cabecera, 'ContentType', 'json', 'Timeout', 30);
texto = weboptions('HeaderFields', cabecera, 'ContentType', 'text', ...
                  'CharacterEncoding', 'UTF-8', 'Timeout', 30);
json = weboptions('HeaderFields', cabecera, 'ContentType', 'json', ...
                 'MediaType', 'application/json', 'Timeout', 30);

documento = webread([sesion.url '/v1/ejemplos/buck'], texto);
trabajo = webwrite([sesion.url '/v1/simulaciones'], ['{"documento":' char(documento) '}'], json);
urlTrabajo = [sesion.url '/v1/simulaciones/' trabajo.id];
inicio = tic;
while toc(inicio) < 120
    estado = webread(urlTrabajo, op);
    if strcmp(estado.estado, 'completada')
        r = webread([urlTrabajo '/resultados'], 'senales', 'v:out', 'puntos', 2000, op);
        fprintf('%d muestras, t final = %.4g s, v:out final = %.4g V\n', ...
                size(r.datos, 1), r.datos(end, 1), r.datos(end, 2));
        return
    end
    if any(strcmp(estado.estado, {'cancelada', 'tiempo_agotado', 'error'}))
        error('KAPSIM:Simulacion', 'La simulación terminó con estado %s.', estado.estado);
    end
    pause(0.2);
end
error('KAPSIM:Espera', 'Se agotó el plazo de espera. Trabajo: %s.', trabajo.id);
end
