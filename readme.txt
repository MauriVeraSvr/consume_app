## En Windows.
1. Modificar la política de  ejecución solo para tu sesión actual.
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
2. Activamos el entorno virtual.
  py -m venv env
  .\env\Scripts\Activate.ps1
3. Instalamos las librerías necesarias.
  pip install -r requirements.txt

## En linux.
1. Instalamos el entorno virtual.
uv venv
source /venv/bin/activate
2. Instalamos los paquetes.
uv pip install -r requirements.txt