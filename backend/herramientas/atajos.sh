# Atajos para administrar KRISHNA desde la terminal del servidor: crear usuarios, mandarles
# enlaces, cambiar la cuenta de correo. «ayuda» los muestra todos.
#
# No se corre: se carga en la terminal. En el servidor se agrega una sola vez esta linea al
# ~/.bashrc, y desde ahi estan en cada sesion:
#
#   [ -f ~/krishna/backend/herramientas/atajos.sh ] && . ~/krishna/backend/herramientas/atajos.sh
#
# Supone que KRISHNA esta en ~/krishna, como en parra. El despliegue deja ese directorio
# igual al repositorio, asi que un cambio aqui llega solo al servidor con el siguiente
# despliegue. Es para Linux: sed -i sin sufijo es el de GNU.

# --no-deps, como en el despliegue: sin eso, si alguna caja viene de un compose.yaml anterior,
# podman-compose 1.5 baja todas las cajas antes de correr el comando, y KRISHNA se cae.
k-usuarios() { (cd ~/krishna && podman compose run --rm --no-deps servicio python -m krishna.comandos.usuarios "$@"); }
alias listar-usuarios="k-usuarios listar"
alias crear-usuario="k-usuarios crear"
alias poner-correo="k-usuarios correo"
alias mandar-enlace="k-usuarios enlace"
alias asignar-unidad="k-usuarios unidad"
alias cambiar-clave="k-usuarios clave"
alias cambiar-rol="k-usuarios rol"
alias renombrar-usuario="k-usuarios renombrar"
alias cambiar-nombre="k-usuarios nombre"
alias desactivar-usuario="k-usuarios desactivar"
alias eliminar-usuario="k-usuarios eliminar"

# La cuenta de Gmail por donde KRISHNA manda los correos. Pide el Gmail y su contraseña de
# aplicacion, sin mostrarla; reemplaza la cuenta que habia en el .env y reinicia el
# servicio para que la use. Para cambiar solo la contraseña, se escribe el mismo Gmail.
correo-de-krishna() {
  (
    cd ~/krishna || exit 1
    read -rp "Gmail que manda los correos: " CORREO || exit 1
    read -rsp "Su contraseña de aplicación: " CLAVE || exit 1
    echo
    sed -i '/^KRISHNA_CORREO_/d' .env
    printf '\nKRISHNA_CORREO_SERVIDOR=smtp.gmail.com\nKRISHNA_CORREO_PUERTO=587\nKRISHNA_CORREO_USUARIO=%s\nKRISHNA_CORREO_CLAVE=%s\nKRISHNA_CORREO_REMITENTE="KRISHNA <%s>"\n' "$CORREO" "${CLAVE// /}" "$CORREO" >> .env
    chmod 600 .env
    podman compose up -d --force-recreate servicio && echo "Listo: KRISHNA manda los correos desde $CORREO."
  )
}

# El mismo despliegue del CD, con lo ultimo de develop, para cuando el runner no puede correrlo.
# No espera al CI: se usa cuando las pruebas de ese commit ya pasaron.
desplegar-krishna() {
  (
    cd ~/krishna || exit 1
    git fetch origin develop || exit 1
    COMMIT=$(git rev-parse FETCH_HEAD) bash <(git show FETCH_HEAD:.github/workflows/cd.yml | sed -n '/run: |/,$p' | sed '1d;s/^          //')
  )
}

# Los respaldos (docs/DESPLIEGUE-PARRA.md, seccion 7). Cada despliegue respalda la base y los
# libros y prueba el respaldo en un simulacro, solo; estos son para respaldar a mano, ver los
# respaldos y devolver sus libros. Como todo en parra, corren en cajas: el codigo viene en la
# imagen del servicio, y el pg_dump, en la caja de la base.
k-imagen() { podman inspect --format '{{.ImageName}}' krishna_servicio_1; }
respaldar-krishna() {
  (set -o pipefail
   podman exec krishna_base_1 pg_dump -U krishna krishna \
     | podman run --rm -i --network none -v krishna-libros:/libros:ro -v krishna-respaldos:/respaldos \
         "$(k-imagen)" python -m krishna.comandos.respaldos respaldar --a-mano --fecha "$(date +%Y-%m-%d-%H%M)")
}
listar-respaldos() { podman run --rm --network none -v krishna-respaldos:/respaldos:ro "$(k-imagen)" python -m krishna.comandos.respaldos listar; }
devolver-libros() { podman run --rm --network none -v krishna-respaldos:/respaldos:ro -v krishna-libros:/libros "$(k-imagen)" python -m krishna.comandos.respaldos devolver-libros "$@"; }

ayuda() {
  cat <<'AYUDA'

Comandos de KRISHNA. Funcionan desde cualquier carpeta del servidor.

  listar-usuarios
      Muestra los usuarios: rol, unidad, correo, si ya puso su contraseña y si tiene la app.

  crear-usuario USUARIO --rol ROL --nombre "NOMBRE" --correo CORREO
      Crea un usuario y le manda al correo un enlace para poner su contraseña y su app.

  poner-correo USUARIO CORREO
      Le registra o le cambia el correo a un usuario.

  mandar-enlace USUARIO
      Le manda un enlace nuevo. Sirve también si perdió el teléfono: configura la app otra vez.

  asignar-unidad USUARIO "UNIDAD"
      Le asigna su unidad a un referente. Sin unidad no ve ningún indicador.

  cambiar-clave USUARIO
      Le pone una contraseña a mano, que pide dos veces. Solo si ya tiene la app.

  cambiar-rol USUARIO ROL
      Le cambia el rol y cierra sus sesiones.

  renombrar-usuario USUARIO NUEVO
      Le cambia el usuario con que entra. Su correo, su contraseña y su app siguen iguales.

  cambiar-nombre USUARIO "NOMBRE"
      Le cambia el nombre de la persona.

  desactivar-usuario USUARIO
      No lo deja entrar más y cierra sus sesiones.

  eliminar-usuario USUARIO
      Lo borra, si nunca registró nada. Pide escribir el usuario de nuevo.

  correo-de-krishna
      Cambia el Gmail por donde KRISHNA manda los correos, o su contraseña de aplicación.

  desplegar-krishna
      Despliega lo último de develop a mano, si el runner no puede. No espera las pruebas.

  respaldar-krishna
      Respalda ahora la base y los libros. Ese respaldo no se borra solo.

  listar-respaldos
      Muestra los respaldos, lo que pesan y lo que dijeron los últimos simulacros.

  devolver-libros RESPALDO
      Vuelve a poner en el volumen los libros de un respaldo. Agrega y no borra.

Roles:    direccion, referente, informacion_para_la_gestion,
           gestion_estrategica, administrador
Unidades:  Curso de Vida, Gestión Estratégica, Condiciones de Salud,
           Vacunatorio, Farmacia, Cuidados Integrales

AYUDA
}
