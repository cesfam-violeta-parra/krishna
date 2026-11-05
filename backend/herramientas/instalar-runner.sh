#!/bin/bash
# Instala en parra el runner de GitHub Actions que despliega KRISHNA, como servicio de la
# cuenta, sin permisos de administrador. Para que sirve y como se protege esta en
# docs/DESPLIEGUE-PARRA.md.
#
# Se manda desde el Mac, en dos pasos. El segundo le entrega por la entrada estandar el permiso
# de registro que da GitHub, que dura una hora: asi no queda en la pantalla ni en la linea de
# ningun comando, donde en un servidor compartido lo veria cualquiera con ps.
#
#   ssh CUENTA@SERVIDOR 'cat > ~/instalar-runner.sh' < backend/herramientas/instalar-runner.sh
#   gh api -X POST repos/cesfam-violeta-parra/krishna/actions/runners/registration-token --jq .token | ssh CUENTA@SERVIDOR 'bash ~/instalar-runner.sh'

set -euo pipefail

VERSION=2.338.2
# La suma que GitHub publica para esa version. Un paquete distinto no se instala.
SUMA=baebf204307bac6193480852732f0aba2ae97b6c5597c244f4d5558390147c40
REPOSITORIO=cesfam-violeta-parra/krishna
CARPETA=$HOME/actions-runner
# La documentacion del runner pide tenerlo fuera de su carpeta.
GUARDIA=$HOME/.config/krishna-runner/guardia.sh
SERVICIO=krishna-runner.service

read -r PERMISO || true
if [[ -z "${PERMISO:-}" ]]; then
  echo "Falta el permiso de registro por la entrada estandar." >&2
  exit 1
fi

if [[ -f "$CARPETA/.runner" ]]; then
  echo "El runner ya esta instalado en $CARPETA." >&2
  exit 1
fi

# El guardia va antes que todo: el runner no puede quedar en linea sin el.
mkdir -p "$(dirname "$GUARDIA")"
cat > "$GUARDIA" <<'FIN_DEL_GUARDIA'
#!/bin/bash
# Corre antes de cada trabajo que le llega a este runner. El runner tiene a su disposicion
# la cuenta entera de parra, asi que solo deja pasar el despliegue de develop: un trabajo
# con otro origen, como un pull request desde un fork, no corre aqui. El env de un flujo no
# llega a este script, asi que no puede cambiar estas variables.
if [ "$GITHUB_REPOSITORY" = "cesfam-violeta-parra/krishna" ] \
  && [ "$GITHUB_EVENT_NAME" = "workflow_run" ] \
  && [ "$GITHUB_REF" = "refs/heads/develop" ] \
  && [ "$GITHUB_WORKFLOW_REF" = "cesfam-violeta-parra/krishna/.github/workflows/cd.yml@refs/heads/develop" ]; then
  exit 0
fi

echo "Este runner solo acepta el despliegue de develop. Rechazado: $GITHUB_EVENT_NAME en $GITHUB_REF." >&2

# Salir con error no basta: el runner marca el trabajo como fallido, pero sigue con sus pasos,
# y uno con if: always() correria igual. Por eso se cierra el proceso que ejecuta el trabajo.
proceso=$PPID
while [ "$proceso" -gt 1 ]; do
  if [ "$(cat "/proc/$proceso/comm")" = "Runner.Worker" ]; then
    kill -9 "$proceso"
    break
  fi
  proceso=$(awk '/^PPid:/ {print $2}' "/proc/$proceso/status")
done
exit 1
FIN_DEL_GUARDIA
chmod 700 "$GUARDIA"

mkdir -p "$CARPETA"
cd "$CARPETA"
PAQUETE=actions-runner-linux-x64-$VERSION.tar.gz
curl --proto '=https' -fsSL -o "$PAQUETE" "https://github.com/actions/runner/releases/download/v$VERSION/$PAQUETE"
echo "$SUMA  $PAQUETE" | sha256sum -c -
tar xzf "$PAQUETE"
rm "$PAQUETE"

# El permiso va por la variable y no como argumento, por lo mismo de arriba. Solo con la
# etiqueta parra: asi ningun flujo lo pide sin querer con self-hosted.
ACTIONS_RUNNER_INPUT_TOKEN=$PERMISO ./config.sh --unattended \
  --url "https://github.com/$REPOSITORIO" \
  --name parra --labels parra --no-default-labels --work _work --replace

# config.sh acaba de crear .env, que el runner lee cada vez que arranca.
echo "ACTIONS_RUNNER_HOOK_JOB_STARTED=$GUARDIA" >> .env

# Lo mismo que hace svc.sh, que no sirve aqui porque pide sudo.
cp bin/runsvc.sh runsvc.sh
chmod 755 runsvc.sh
mkdir -p "$HOME/.config/systemd/user"
cat > "$HOME/.config/systemd/user/$SERVICIO" <<'FIN_DEL_SERVICIO'
[Unit]
Description=Runner de GitHub Actions que despliega KRISHNA
After=network-online.target

[Service]
ExecStart=%h/actions-runner/runsvc.sh
WorkingDirectory=%h/actions-runner
# Al detenerlo solo se cierra el runner, como en la plantilla oficial: las cajas de Podman
# que levanto un despliegue siguen andando.
KillMode=process
KillSignal=SIGTERM
TimeoutStopSec=5min
Restart=on-failure
RestartSec=30

[Install]
WantedBy=default.target
FIN_DEL_SERVICIO
systemctl --user daemon-reload
systemctl --user enable --now "$SERVICIO"

sleep 5
echo "Servicio $SERVICIO: $(systemctl --user is-active "$SERVICIO")"
