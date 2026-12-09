# Infraestructura de KRISHNA

Cómo está montado el entorno de demostración de KRISHNA — Plataforma de Gobernanza de
Indicadores para la APS — que corre en un portátil: la máquina virtual, el dominio, el túnel
y los servicios. Escrito el 5 de septiembre de 2026.

> **KRISHNA ya no corre aquí.** Desde el 14 de septiembre de 2026 vive en el servidor
> parra de la Universidad del Bío-Bío, y se despliega solo con cada push. Eso está en
> [`DESPLIEGUE-PARRA.md`](DESPLIEGUE-PARRA.md). Este documento se conserva porque
> describe el entorno de demostración y cómo se publica un sitio con un túnel.

> **Esto no es producción.** Es un entorno de desarrollo y demostración que vive en un
> portátil. Al final del documento está lo que cambiaría en un servidor real.

---

## 1 · El recorrido de una visita

```
   visitante
      │  1. ¿dónde queda demo.krishnasalud.cl?
      ▼
   DNS  ──►  "en Cloudflare"
      │
      │  2. llama a Cloudflare
      ▼
   Cloudflare
      │
      │  3. usa la conexión que la VM dejó abierta
      ▼
   cloudflared   (dentro de la VM)
      │
      │  4. mira config.yml: demo → puerto 8000
      ▼
   servidor web en 127.0.0.1:8000
      │
      │  5. entrega la página
      ▼
   vuelve por el mismo camino
```

**La clave del paso 3:** la VM sale hacia Cloudflare y mantiene la conexión abierta.
Cloudflare nunca inicia la conexión hacia la casa. Por eso no hay puertos abiertos en el
router ni la IP doméstica queda expuesta.

---

## 2 · El dominio

```
   krishnasalud.cl        registrado en NIC Chile
        │
        │  nameservers delegados
        ▼
   algin.ns.cloudflare.com
   samara.ns.cloudflare.com
        │
        ▼
   demo.krishnasalud.cl → CNAME al túnel (proxied)
```

El registro en NIC Chile solo dice **quién resuelve el dominio**. Toda la configuración de
registros vive en Cloudflare.

El ápice `krishnasalud.cl` no tiene registro: solo responde `demo`.

**Agregar un subdominio** no requiere entrar al panel de Cloudflare:

```bash
cloudflared tunnel route dns krishna nuevo.krishnasalud.cl
```

---

## 3 · La máquina virtual

```
   Nombre     servidor
   Sistema    Ubuntu 24.04.4 LTS (arm64)
   IP         192.168.252.3
   CPU        4
   Memoria    7,7 GiB
   Disco      58 GiB (3,9 usados)
   Gestor     multipass 1.16.3
```

Corre sobre un Mac con chip Apple, por eso **todo lo que se instale debe ser arm64**.

```bash
multipass list                      # ver estado
multipass start servidor            # encender
multipass shell servidor            # entrar
multipass exec servidor -- COMANDO  # ejecutar sin entrar
```

> `multipass` es un comando **del Mac**. Dentro de la VM no existe. El prompt indica dónde
> estás parado: `ubuntu@servidor` significa que ya estás adentro.

Multipass instala un `LaunchDaemon` en macOS, así que su demonio arranca con el Mac y
vuelve a levantar las instancias que estaban corriendo.

---

## 4 · El túnel de Cloudflare

```
   Nombre       krishna
   ID           3b920758-9263-48a9-a5fb-2583c9612953
   Creado       5 de septiembre de 2026
   Conexiones   4 simultáneas — Santiago y São Paulo
```

Es un **túnel con nombre**, no uno temporal: tiene identificador estable, credenciales
propias y DNS real. Los túneles de `trycloudflare.com` cambian de URL y se caen.

**`~/.cloudflared/config.yml`**

```yaml
tunnel: 3b920758-9263-48a9-a5fb-2583c9612953
credentials-file: /home/ubuntu/.cloudflared/3b920758-....json

ingress:
  - hostname: demo.krishnasalud.cl
    service: http://127.0.0.1:8000
  - service: http_status:404
```

**La regla `http_status:404` va siempre al final.** Es el «si no coincide con nada,
rechaza». Cualquier regla escrita después de ella se ignora, y sin ella quedaría expuesto
más de lo que se quiere.

---

## 5 · Los servicios

Los dos procesos son servicios de systemd. Antes corrían sueltos en una terminal y morían
al cerrarla.

**`/etc/systemd/system/krishna-web.service`**

```ini
[Unit]
Description=KRISHNA - servidor web de demostracion
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=ubuntu
WorkingDirectory=/home/ubuntu/publico
ExecStart=/usr/bin/python3 -m http.server 8000 --bind 127.0.0.1
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
```

**`/etc/systemd/system/cloudflared.service`** es equivalente, ejecutando
`cloudflared --no-autoupdate --config ~/.cloudflared/config.yml tunnel run krishna`.

Las líneas que importan:

```
   Restart=always          si se cae, systemd lo levanta
   RestartSec=3            espera 3 segundos entre intentos
   WantedBy=multi-user     arranca al encender la máquina
   --bind 127.0.0.1        solo escucha a sí mismo; el túnel entra por ahí
                           y nadie más en la red puede alcanzarlo
```

```bash
sudo systemctl daemon-reload                     # releer los archivos
sudo systemctl enable --now krishna-web          # activar y arrancar
systemctl status krishna-web                     # ver estado
journalctl -u cloudflared -f                     # ver registro en vivo
```

**Verificado:** se mataron ambos con `SIGKILL` y systemd los revivió con PIDs nuevos sin
que el sitio dejara de responder.

---

## 6 · La llave de despliegue

El código se clona desde GitHub con una **llave de despliegue de solo lectura**, no con
usuario y contraseña ni con un token personal.

```
   ~/.ssh/krishna_deploy       privada · permisos 600 · nunca sale de la VM
   ~/.ssh/krishna_deploy.pub   pública  · registrada en GitHub
```

**`~/.ssh/config`**

```
Host github.com
  IdentityFile ~/.ssh/krishna_deploy
  IdentitiesOnly yes
```

Por qué así y no con un token:

| Token personal | Llave de despliegue |
|---|---|
| Accede a todos tus repositorios | Solo a este |
| Puede escribir | Solo lectura |
| Hay que rotarlo | No expira |
| Se teclea a mano | Nadie escribe nada |

El servidor **baja** código, nunca lo sube. Darle permiso de escritura sería regalar
capacidad que no necesita.

```bash
# generar el par
ssh-keygen -t ed25519 -f ~/.ssh/krishna_deploy -N "" -C "servidor-krishna"

# registrar la pública (desde el Mac)
gh repo deploy-key add archivo.pub --repo OrvarOddr/krishna --title "VM servidor"
```

---

## 7 · Levantarlo si se cayó todo

```bash
# 1. desde el Mac
multipass start servidor

# 2. los servicios arrancan solos; comprobar
multipass exec servidor -- systemctl is-active krishna-web cloudflared

# 3. comprobar desde internet
curl -I https://demo.krishnasalud.cl
```

Si algo no arrancó:

```bash
multipass exec servidor -- sudo systemctl restart krishna-web cloudflared
multipass exec servidor -- journalctl -u cloudflared -n 30 --no-pager
```

---

## 8 · Agregar otro sitio

**Un sitio = un programa = un puerto.**

```
   VM
   ├── sitio 1  →  8000
   ├── sitio 2  →  8001
   ├── la API   →  8080
   └── cloudflared reparte según el nombre del dominio
```

Tres pasos:

1. Levantarlo en un puerto libre, con su propio servicio de systemd.
2. Agregar la entrada en `config.yml`, **antes** de la regla `404`.
3. Crear el DNS y reiniciar:

```bash
cloudflared tunnel route dns krishna nuevo.krishnasalud.cl
sudo systemctl restart cloudflared
```

No hace falta otro túnel, ni otra VM, ni más direcciones IP.

Conviene llevar una lista de qué puerto usa cada cosa: a los tres o cuatro servicios ya
nadie se acuerda.

---

## 9 · Herramientas instaladas

```
   Neovim 0.12.5        en /opt/nvim, enlazado a /usr/local/bin/nvim
   AstroNvim            43 complementos
   Docker               instalado, sin contenedores todavía
   ripgrep, fd-find     búsqueda
   gcc, make            compilación de resaltadores de sintaxis
   node 18, npm         servidores de lenguaje
```

**Sobre Neovim:** `apt` entrega la 0.9.5 porque Ubuntu congela versiones al sacar una
release. Se instaló la 0.12.5 a mano en `/opt` y se enlazó a `/usr/local/bin`, que va antes
que `/usr/bin` en el `PATH`. Ambas conviven; gana la nueva. Para volver atrás basta borrar
el enlace.

---

## 10 · Qué falta para que esto sea producción

Lo de systemd es exactamente lo que se hace en un servidor real. Lo demás no.

```
   python3 -m http.server        →  nginx, o la aplicación con gunicorn detrás
   correr como usuario "ubuntu"  →  usuario de sistema sin shell ni directorio propio
   credenciales en ~/            →  /etc/, propiedad de root
   unidad systemd sin blindaje   →  ProtectSystem, PrivateTmp, NoNewPrivileges
   sin autenticación             →  Cloudflare Access delante
   sin cortafuegos               →  reglas explícitas
   sin monitoreo                 →  algo que avise cuando se cae
   sin respaldos                 →  respaldos con prueba de restitución
```

### El límite de fondo

El Mac es un **portátil**. Cuando duerme, la VM se congela y el sitio se cae. Ningún
servicio dentro de la VM puede evitarlo.

```bash
caffeinate -dims     # mantiene el Mac despierto mientras corra; se corta con Ctrl+C
```

### Y la diferencia que más importa

Esto es un **servidor mascota**: hecho a mano, único, y si se pierde hay que acordarse de
cómo estaba armado. Un servidor de producción se describe en un archivo versionado —Ansible,
Dockerfile, cloud-init— y se reconstruye corriendo un comando.

La factibilidad técnica del informe ya lo señala para el servidor del CESFAM, que no tiene
mantención ni respaldos:

> «Contenerizar para que la reconstrucción del entorno no dependa de la máquina.»

Convertir lo que se hizo a mano en un archivo reproducible es el paso natural antes de
desplegar en el establecimiento.
