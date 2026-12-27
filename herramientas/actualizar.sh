#!/bin/bash
# Instala la versión nueva del juego antes de arrancar el servidor, si un administrador lo pidió.
#
# Lo corre systemd como root antes de cada arranque (ExecStartPre=+…, ver docs/publicar.md). Si no
# encuentra la marca que deja el servidor (datos/actualizar), no hace nada. Nunca falla: si algo sale
# mal vuelve a la versión anterior, el servidor arranca igual, y el resultado queda en
# datos/actualizacion.json (se ve en la página de administración).

APP=${TUTTI_APP:-/opt/tutti-frutti/app}
VENV=${TUTTI_VENV:-/opt/tutti-frutti/venv}
DATOS=${TUTTI_DATOS:-/opt/tutti-frutti/datos}
MARCA="$DATOS/actualizar"
RESULTADO="$DATOS/actualizacion.json"
# systemd deja el HOME del usuario del servicio: para root, el suyo, así pip usa su propio caché
export HOME=/root

[ -f "$MARCA" ] || exit 0
rm -f "$MARCA"

registro=$(mktemp)
antes=$(git -C "$APP" rev-parse --short HEAD 2>/dev/null)

instalar() {
  "$VENV/bin/pip" install -q -e "$APP[servidor]" &&
    # que al menos se pueda cargar: si no, systemd lo reiniciaría sin parar
    "$VENV/bin/python" -B -c "import tutti_frutti.servidor.__main__"
}

estado=ok
if ! git -C "$APP" pull --ff-only >>"$registro" 2>&1; then
  estado=error
elif ! instalar >>"$registro" 2>&1; then
  estado=error
  echo "--- No se pudo instalar: se vuelve a $antes" >>"$registro"
  git -C "$APP" reset --keep "$antes" >>"$registro" 2>&1 && instalar >>"$registro" 2>&1
fi
despues=$(git -C "$APP" rev-parse --short HEAD 2>/dev/null)

"$VENV/bin/python" - "$RESULTADO" "$estado" "$antes" "$despues" "$registro" <<'EOF'
import json, sys, time
ruta, estado, antes, despues, registro = sys.argv[1:]
detalle = open(registro, encoding="utf-8", errors="replace").read()[-2000:]
json.dump(
    {"fecha": time.time(), "estado": estado, "antes": antes, "despues": despues, "detalle": detalle},
    open(ruta, "w", encoding="utf-8"), ensure_ascii=False, indent=1,
)
EOF
chown --reference="$DATOS" "$RESULTADO" 2>/dev/null
rm -f "$registro"
echo "actualizar.sh: $estado ($antes -> $despues)"
exit 0
