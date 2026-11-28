"""Integración opcional de KAPSIM con el Escritorio, Inicio y archivos .kapsim."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

if sys.platform == "win32":
    import winreg


RAIZ = Path(__file__).resolve().parents[1]
EXE = RAIZ / "KAPSIM.exe"
ICONO_DOC = RAIZ / "python/kapsim/gui/recursos/marca/documento.ico"
PROGID = "KAPSIM.Document"
EXTENSION = ".kapsim"
CLASES = r"Software\Classes" + "\\"
PROPIETARIO = "KAPSIMIntegrationRoot"
PREDETERMINADO_PROPIO = "KAPSIMDefaultInstalled"
ENLACE = "KAPSIM · Editor.lnk"
DESCRIPCION = "Editor KAPSIM (acceso de integrar_windows.py)"


def powershell(codigo, **datos):
    entorno = dict(os.environ, **datos)
    ejecutable = (Path(os.environ["SystemRoot"]) /
                  "System32/WindowsPowerShell/v1.0/powershell.exe")
    resultado = subprocess.run(
        [str(ejecutable), "-NoProfile", "-NonInteractive", "-Command",
         "$ErrorActionPreference = 'Stop'; "
         "[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false); " + codigo],
        env=entorno, check=True, capture_output=True, encoding="utf-8", errors="replace",
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    return resultado.stdout.strip()


def accesos():
    rutas = json.loads(powershell("""
        @([Environment]::GetFolderPath('DesktopDirectory'),
          [Environment]::GetFolderPath('Programs')) | ConvertTo-Json -Compress
    """))
    return tuple(Path(ruta) / ENLACE for ruta in rutas if ruta)


def acceso_propio(ruta):
    if not ruta.is_file():
        return False
    return powershell("""
        $shell = New-Object -ComObject WScript.Shell
        $link = $shell.CreateShortcut($env:KAPSIM_LINK)
        if ($link.TargetPath -eq $env:KAPSIM_TARGET -and
            $link.Description -eq $env:KAPSIM_DESCRIPTION) { 'propio' }
    """, KAPSIM_LINK=str(ruta), KAPSIM_TARGET=str(EXE),
        KAPSIM_DESCRIPTION=DESCRIPCION) == "propio"


def escribir_acceso(ruta):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    powershell("""
        $shell = New-Object -ComObject WScript.Shell
        $link = $shell.CreateShortcut($env:KAPSIM_LINK)
        $link.TargetPath = $env:KAPSIM_TARGET
        $link.WorkingDirectory = $env:KAPSIM_ROOT
        $link.IconLocation = "$($env:KAPSIM_TARGET),0"
        $link.Description = $env:KAPSIM_DESCRIPTION
        $link.Save()
    """, KAPSIM_LINK=str(ruta), KAPSIM_TARGET=str(EXE), KAPSIM_ROOT=str(RAIZ),
        KAPSIM_DESCRIPTION=DESCRIPCION)


def leer(clave, nombre="", *, base=None):
    try:
        with winreg.OpenKey(base or winreg.HKEY_CURRENT_USER, clave) as entrada:
            return winreg.QueryValueEx(entrada, nombre)
    except FileNotFoundError:
        return None


def existe_clave(clave):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, clave):
            return True
    except FileNotFoundError:
        return False


def escribir_valor(clave, nombre, dato):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, clave) as entrada:
        winreg.SetValueEx(entrada, nombre, 0, dato[1], dato[0])


def retirar_valor(clave, nombre, dato):
    if leer(clave, nombre) == dato:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, clave, 0, winreg.KEY_SET_VALUE) as entrada:
            winreg.DeleteValue(entrada, nombre)


def retirar_claves_vacias(claves):
    for clave in claves:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, clave) as entrada:
                subclaves, valores, _ = winreg.QueryInfoKey(entrada)
            if subclaves == valores == 0:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, clave)
        except FileNotFoundError:
            pass


def asociaciones():
    progid = CLASES + PROGID
    extension = CLASES + EXTENSION
    open_with = extension + r"\OpenWithProgids"
    return (
        (progid, PROPIETARIO, (str(RAIZ), winreg.REG_SZ)),
        (progid, "", ("Documento KAPSIM", winreg.REG_SZ)),
        (progid + r"\DefaultIcon", "", (f'"{ICONO_DOC}",0', winreg.REG_SZ)),
        (progid + r"\shell\open\command", "", (f'"{EXE}" "%1"', winreg.REG_SZ)),
        (open_with, PROGID, (b"", winreg.REG_NONE)),
        (extension, "", (PROGID, winreg.REG_SZ)),
    )


def plan_registro(deshacer):
    valores = asociaciones()
    clave, nombre, dato = valores[0]
    propietario = leer(clave, nombre)
    marca_default = (clave, PREDETERMINADO_PROPIO, (1, winreg.REG_DWORD))
    if deshacer:
        if propietario != dato:
            print("Asociación: este worktree no tiene una integración registrada.")
            return []
        candidatos = valores[:-1]
        if leer(*marca_default[:2]) == marca_default[2]:
            candidatos += (marca_default, valores[-1])
        return [fila for fila in reversed(candidatos) if leer(*fila[:2]) == fila[2]]

    if propietario != dato and (existe_clave(clave) or
                                 leer(*valores[-2][:2]) is not None):
        raise ValueError(f"Ya existe un registro {PROGID} ajeno a esta carpeta.")
    plan = []
    for entrada, campo, valor in valores[:-1]:
        actual = leer(entrada, campo)
        if actual is None:
            plan.append((entrada, campo, valor))
        elif actual != valor:
            raise ValueError(f"Existe un valor distinto en HKCU\\{entrada}.")

    eleccion = leer(r"Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts"
                    r"\.kapsim\UserChoice", "ProgId")
    predeterminado = leer(EXTENSION, base=winreg.HKEY_CLASSES_ROOT)
    if eleccion is None and predeterminado is None:
        if leer(*marca_default[:2]) is None:
            plan.append(marca_default)
        plan.append(valores[-1])
    else:
        print("Se conserva la aplicación predeterminada actual de .kapsim.")
    return plan


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--deshacer", action="store_true", help="Retira la integración de esta carpeta.")
    parser.add_argument("--simular", action="store_true", help="Muestra las acciones sin escribir cambios.")
    args = parser.parse_args()
    if sys.platform != "win32":
        parser.error("El script necesita Windows.")
    try:
        if not args.deshacer and not (EXE.is_file() and ICONO_DOC.is_file()):
            raise ValueError("Faltan KAPSIM.exe o documento.ico. Compile el lanzador primero.")
        acciones = plan_registro(args.deshacer)
        enlaces = []
        for ruta in accesos():
            propio = acceso_propio(ruta)
            if args.deshacer and propio:
                enlaces.append(ruta)
            elif not args.deshacer and not ruta.exists():
                enlaces.append(ruta)
            else:
                print(f"Se conserva: {ruta}" if ruta.exists() else f"No existe: {ruta}")

        for clave, nombre, dato in acciones:
            verbo = "Retirar" if args.deshacer else "Registrar"
            print(f"{verbo} HKCU\\{clave} [{nombre or 'Predeterminado'}] = {dato[0]!r}")
        for ruta in enlaces:
            print(f"{'Retirar' if args.deshacer else 'Crear'} acceso: {ruta} → {EXE}")
        if args.simular:
            print("Simulación completada.")
            return 0

        for accion in acciones:
            if args.deshacer:
                retirar_valor(*accion)
            else:
                escribir_valor(*accion)
        if args.deshacer and acciones:
            base = CLASES + PROGID
            retirar_claves_vacias([base + ruta for ruta in (
                r"\shell\open\command", r"\shell\open", r"\shell", r"\DefaultIcon", "",
            )])
        for ruta in enlaces:
            if args.deshacer:
                if acceso_propio(ruta):
                    ruta.unlink()
            elif not ruta.exists():
                escribir_acceso(ruta)
        if acciones:
            import ctypes
            ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)
        return 0
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"Integración de KAPSIM: {error}", file=sys.stderr)
        if isinstance(error, subprocess.CalledProcessError) and error.stderr:
            print(error.stderr.strip(), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
