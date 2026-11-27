#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <shellapi.h>
#include <shlwapi.h>
#include <wchar.h>

/* CreateProcessW admite hasta 32767 caracteres, incluido el terminador. */
enum { CAPACIDAD = 32767 };

static void aviso(const wchar_t *mensaje, const wchar_t *ruta)
{
    wchar_t texto[CAPACIDAD];
    if (!ruta || swprintf(texto, CAPACIDAD, L"%ls\n\n%ls", mensaje, ruta) < 0) {
        MessageBoxW(NULL, mensaje, L"KAPSIM · Error de inicio", MB_OK | MB_ICONERROR);
        return;
    }
    MessageBoxW(NULL, texto, L"KAPSIM · Error de inicio", MB_OK | MB_ICONERROR);
}

static BOOL es_archivo(const wchar_t *ruta)
{
    const DWORD atributos = GetFileAttributesW(ruta);
    return atributos != INVALID_FILE_ATTRIBUTES && !(atributos & FILE_ATTRIBUTE_DIRECTORY);
}

static BOOL ruta_completa(const wchar_t *ruta, wchar_t *salida)
{
    const DWORD n = GetFullPathNameW(ruta, CAPACIDAD, salida, NULL);
    return n > 0 && n < CAPACIDAD;
}

static BOOL relativa_al_exe(const wchar_t *raiz, const wchar_t *ruta, wchar_t *salida)
{
    wchar_t combinada[CAPACIDAD];
    return swprintf(combinada, CAPACIDAD, L"%ls\\%ls", raiz, ruta) >= 0 &&
           ruta_completa(combinada, salida);
}

static BOOL buscar_python(const wchar_t *raiz, wchar_t *pythonw)
{
    wchar_t configurado[CAPACIDAD];
    wchar_t marcador[CAPACIDAD];
    const DWORD n = GetEnvironmentVariableW(L"KAPSIM_PYTHONW", configurado, CAPACIDAD);
    if (n > 0) {
        if (n >= CAPACIDAD ||
            !(PathIsRelativeW(configurado) ? relativa_al_exe(raiz, configurado, pythonw)
                                          : ruta_completa(configurado, pythonw))) {
            aviso(L"La ruta configurada en KAPSIM_PYTHONW no es válida.", NULL);
            return FALSE;
        }
    } else if (!relativa_al_exe(raiz, L".venv\\Scripts\\pythonw.exe", pythonw)) {
        aviso(L"No se pudo resolver la ruta del entorno de Python.", NULL);
        return FALSE;
    } else if (!es_archivo(pythonw) && relativa_al_exe(raiz, L".git", marcador) &&
               es_archivo(marcador) &&
               relativa_al_exe(raiz, L"..\\..\\kapsim\\.venv\\Scripts\\pythonw.exe", configurado) &&
               es_archivo(configurado)) {
        wcscpy(pythonw, configurado);
    }

    if (!es_archivo(pythonw)) {
        aviso(L"No se encontró pythonw.exe en el entorno de KAPSIM. Compruebe la carpeta "
              L".venv o configure KAPSIM_PYTHONW con la ruta a pythonw.exe. "
              L"Puede usar KAPSIM.bat para diagnóstico.", pythonw);
        return FALSE;
    }
    return TRUE;
}

/* Ambos argumentos variables son rutas Win32 absolutas: sin comillas internas.
   Duplicar barras finales conserva la ruta al cerrar el argumento entre comillas. */
static int barras_finales(const wchar_t *ruta)
{
    int total = 0;
    size_t i = wcslen(ruta);
    while (i > 0 && ruta[--i] == L'\\')
        ++total;
    return total;
}

static BOOL iniciar(const wchar_t *raiz, const wchar_t *pythonw, const wchar_t *archivo)
{
    wchar_t argumento[CAPACIDAD];
    wchar_t comando[CAPACIDAD];
    int n;
    if (archivo) {
        if (!ruta_completa(archivo, argumento) || wcschr(argumento, L'"')) {
            aviso(L"No se pudo interpretar la ruta del documento.", archivo);
            return FALSE;
        }
        const size_t longitud = wcslen(argumento);
        const size_t extras = (size_t)barras_finales(argumento);
        if (longitud + extras >= CAPACIDAD) {
            aviso(L"La ruta del documento supera la longitud admitida por Windows.", archivo);
            return FALSE;
        }
        wmemset(argumento + longitud, L'\\', extras);
        argumento[longitud + extras] = L'\0';
        n = swprintf(comando, CAPACIDAD, L"\"%ls\" -B -m kapsim.cli gui -- \"%ls\"",
                     pythonw, argumento);
    } else {
        n = swprintf(comando, CAPACIDAD, L"\"%ls\" -B -m kapsim.cli gui", pythonw);
    }
    if (n < 0) {
        aviso(L"La línea de comandos supera la longitud admitida por Windows.", archivo);
        return FALSE;
    }

    STARTUPINFOW inicio = {0};
    PROCESS_INFORMATION proceso;
    inicio.cb = sizeof(inicio);
    if (!CreateProcessW(pythonw, comando, NULL, NULL, FALSE, CREATE_NO_WINDOW,
                        NULL, raiz, &inicio, &proceso)) {
        const DWORD codigo = GetLastError();
        wchar_t razon[512] = L"";
        wchar_t mensaje[760];
        FormatMessageW(FORMAT_MESSAGE_FROM_SYSTEM | FORMAT_MESSAGE_IGNORE_INSERTS,
                       NULL, codigo, 0, razon, 512, NULL);
        swprintf(mensaje, 760,
                 L"No se pudo ejecutar Python para KAPSIM (error %lu).\n%ls\n"
                 L"Compruebe el entorno o abra KAPSIM.bat para diagnóstico.",
                 (unsigned long)codigo, razon);
        aviso(mensaje, pythonw);
        return FALSE;
    }
    CloseHandle(proceso.hThread);
    CloseHandle(proceso.hProcess);
    return TRUE;
}

int WINAPI wWinMain(HINSTANCE instancia, HINSTANCE anterior, PWSTR linea, int mostrar)
{
    (void)instancia;
    (void)anterior;
    (void)linea;
    (void)mostrar;

    wchar_t raiz[CAPACIDAD], pythonw[CAPACIDAD], ruta[CAPACIDAD];
    const DWORD n = GetModuleFileNameW(NULL, raiz, CAPACIDAD);
    wchar_t *separador = n > 0 && n < CAPACIDAD ? wcsrchr(raiz, L'\\') : NULL;
    if (!separador) {
        aviso(L"No se pudo encontrar la carpeta del lanzador KAPSIM.", NULL);
        return 1;
    }
    /* Conserva la barra cuando el ejecutable reside en la raíz de una unidad. */
    if (separador == raiz + 2) ++separador;
    *separador = L'\0';
    if (!buscar_python(raiz, pythonw))
        return 1;

    if (!relativa_al_exe(raiz, L"python", ruta) ||
        !SetEnvironmentVariableW(L"PYTHONPATH", ruta) ||
        !SetEnvironmentVariableW(L"PYTHONDONTWRITEBYTECODE", L"1")) {
        aviso(L"No se pudo preparar la ruta de módulos de KAPSIM.", raiz);
        return 1;
    }
    if (relativa_al_exe(raiz, L"build\\kapsim_core.dll", ruta) && es_archivo(ruta))
        SetEnvironmentVariableW(L"KAPSIM_DLL", ruta);

    int cantidad = 0;
    wchar_t **argumentos = CommandLineToArgvW(GetCommandLineW(), &cantidad);
    if (!argumentos) {
        aviso(L"No se pudieron leer los argumentos del lanzador.", NULL);
        return 1;
    }
    BOOL correcto = TRUE;
    if (cantidad == 1)
        correcto = iniciar(raiz, pythonw, NULL);
    for (int i = 1; correcto && i < cantidad; ++i)
        correcto = iniciar(raiz, pythonw, argumentos[i]);
    LocalFree(argumentos);
    return correcto ? 0 : 1;
}
