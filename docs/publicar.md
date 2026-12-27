# Publicar el juego para los amigos

Igual que el truco: un contenedor LXC en Proxmox, un túnel de Cloudflare y Cloudflare Access adelante. Los amigos entran desde cualquier lugar por `https://tutti.hugavi.com` (cambiá el subdominio si preferís otro):

```
Navegador ──HTTPS──► Cloudflare Access (solo mails permitidos, código por mail)
                         │  túnel saliente (sin abrir puertos en el router)
                         ▼
LXC "tutti-frutti": cloudflared ─► servidor en 127.0.0.1:8000 ─► Ollama (192.168.1.94)
```

- El juego no tiene cuentas ni claves: la puerta es Access. Por eso el servidor escucha solo en `127.0.0.1` y todo entra por el túnel.
- El túnel es nuevo, uno por contenedor. El del truco no sirve: su firewall no lo deja llegar a otras máquinas de la red.
- El orden importa: primero la regla de Access y después el túnel, así la página nunca queda abierta.

## 1. El contenedor

En Proxmox: *Create CT*.

- **Plantilla:** Debian 13 (o Ubuntu 24.04): hace falta Python 3.12 o más nuevo.
- **Tipo:** sin privilegios, con *Nesting* activado (*Options → Features*).
- **Recursos:** 1 núcleo, 1024 MB de RAM y 4 GB de disco alcanzan. El juego es liviano: lo pesado lo hace Ollama en su máquina.
- **Red:** DHCP en `vmbr0`, o una IP fija de la LAN.
- **Nombre:** `tutti-frutti`.

**Entrar por SSH desde la PC** (opcional: es más fácil copiar y pegar). Debian no deja entrar a root con contraseña, así que hay que copiar las claves que ya entran al host de Proxmox. En la consola del nodo (`<CTID>` es el número del contenedor):

```bash
pct exec <CTID> -- mkdir -p -m 700 /root/.ssh
pct push <CTID> /root/.ssh/authorized_keys /root/.ssh/authorized_keys --perms 600
```

Después, desde la PC: `ssh root@<IP del contenedor>`. Sin SSH, desde el nodo se entra con `pct enter <CTID>`.

## 2. El juego

```bash
apt update && apt full-upgrade -y
apt install -y python3 python3-venv git curl openssh-client

adduser --system --group --home /opt/tutti-frutti tutti
mkdir -p /opt/tutti-frutti/datos && chown tutti:tutti /opt/tutti-frutti/datos
```

Si el repositorio es privado, hace falta una *deploy key* de solo lectura:

```bash
ssh-keygen -t ed25519 -N "" -f /root/.ssh/tutti_github -C "tutti-frutti-lxc"
cat /root/.ssh/tutti_github.pub
```

En GitHub: *Amarrete/tutti-frutti → Settings → Deploy keys → Add deploy key*, pegá la línea y dejá **sin** tildar *Allow write access*. Después:

```bash
cat >> /root/.ssh/config <<'EOF2'
Host github.com
  IdentityFile /root/.ssh/tutti_github
EOF2
git clone git@github.com:Amarrete/tutti-frutti.git /opt/tutti-frutti/app
python3 -m venv /opt/tutti-frutti/venv
/opt/tutti-frutti/venv/bin/pip install -e "/opt/tutti-frutti/app[servidor]"
/opt/tutti-frutti/venv/bin/python /opt/tutti-frutti/app/herramientas/bajar_diccionarios.py
```

La interfaz ya viene compilada en `cliente/dist`: no hace falta Node.

Si querés llevarte las palabras que ya juzgó, copiá `C:\Development\Python\tutti-frutti\datos\memoria.sqlite` a `/opt/tutti-frutti/datos/memoria.sqlite` (por ejemplo con WinSCP) y corré `chown tutti:tutti /opt/tutti-frutti/datos/memoria.sqlite`.

## 3. El servicio

`/etc/tutti-frutti.env`:

```bash
TUTTI_OLLAMA=http://192.168.1.94:11434
TUTTI_OLLAMA_MODELO=llama3.1:8b
TUTTI_CF_EQUIPO=hugavi
TUTTI_CF_AUD=
TUTTI_ADMINS=
```

`TUTTI_ADMINS` son los mails que pueden abrir la página de administración, separados por coma: los mismos con los que se entra por Access. `TUTTI_CF_AUD` se completa en el paso 4; mientras esté vacío, comentá también `TUTTI_CF_EQUIPO` con un `#`, porque van juntos. Sin esos datos el juego anda igual, pero nadie entra a la administración y no se guardan los mails.

`/etc/systemd/system/tutti-frutti.service`:

```ini
[Unit]
Description=Tutti Frutti
After=network-online.target
Wants=network-online.target

[Service]
User=tutti
Group=tutti
WorkingDirectory=/opt/tutti-frutti/app
EnvironmentFile=/etc/tutti-frutti.env
ExecStartPre=+/opt/tutti-frutti/app/herramientas/actualizar.sh
ExecStart=/opt/tutti-frutti/venv/bin/python -m tutti_frutti.servidor --host 127.0.0.1 --puerto 8000 --memoria /opt/tutti-frutti/datos/memoria.sqlite
Restart=on-failure
TimeoutStartSec=10min
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=true
PrivateTmp=true
ReadWritePaths=/opt/tutti-frutti/datos

[Install]
WantedBy=multi-user.target
```

```bash
systemctl daemon-reload
systemctl enable --now tutti-frutti
journalctl -u tutti-frutti -n 20     # "Modelo ... cargado en Ollama" y "Uvicorn running"
curl -sI localhost:8000 | head -1    # HTTP/1.1 200 OK
```

`ExecStartPre` es para el botón *Actualizar y reiniciar* (ver *Mantenimiento*): el `+` hace que el script corra como root, con permiso para `git pull` e instalar. Si no hay una actualización pedida, no hace nada. `TimeoutStartSec` le da tiempo a la instalación.

Si no arranca con `226/NAMESPACE`, al contenedor le falta *Nesting*: activalo, o sacá las líneas `Protect*`, `PrivateTmp` y `ReadWritePaths`.

## 4. La regla de Access (antes que el túnel)

En [one.dash.cloudflare.com](https://one.dash.cloudflare.com) (Zero Trust):

1. *Access → Applications → Add an application → Self-hosted*.
2. **Nombre:** Tutti Frutti. **Dominio:** subdominio `tutti`, dominio `hugavi.com`.
3. **Duración de la sesión:** 1 mes.
4. **Política:** nombre `Amigos`, acción *Allow*, *Include → Emails* con los mails de cada uno, incluidos el tuyo y el de Gaby. Si ya tenés el grupo de la familia del truco, podés sumarlo también.
5. **Métodos de entrada:** *One-time PIN* (código por mail), y Google si querés.
6. Guardá. En la aplicación, en *Overview* (o *Basic information*), copiá el **Application Audience (AUD) Tag**. En el contenedor, completá `TUTTI_CF_AUD=` con ese valor y `TUTTI_ADMINS=` con tu mail, descomentá `TUTTI_CF_EQUIPO` y corré `systemctl restart tutti-frutti`.

Para sumar a alguien después: *Access → Applications → Tutti Frutti → Policies → Amigos*.

## 5. El túnel

1. *Networks → Tunnels → Create a tunnel → Cloudflared*, con el nombre `tutti-frutti`.
2. Elegí *Debian*, *64-bit*, y pegá en el contenedor, como root, los comandos que te muestra (instalan `cloudflared` como servicio con su token).
3. Esperá a que diga **Healthy**.
4. Agregá la ruta pública (*Public hostname* o *Published application routes*):
   - **Subdominio:** `tutti`; **dominio:** `hugavi.com`;
   - **Servicio:** `HTTP` y `localhost:8000`.

Los WebSockets pasan por el túnel sin configurar nada. Abrí `https://tutti.hugavi.com`: te pide el mail, te manda el código y entrás al juego. El link de invitación que muestra la sala ya sale con esa dirección.

## 6. El firewall del contenedor

Igual que en el truco: sin IPv6, y el contenedor solo sale a internet, a Ollama y al DNS.

**Sin IPv6**, en el contenedor (copialo sin sangría: el `EOF2` tiene que quedar al principio de la línea):

```bash
cat > /etc/sysctl.d/90-sin-ipv6.conf <<'EOF2'
net.ipv6.conf.all.disable_ipv6 = 1
net.ipv6.conf.default.disable_ipv6 = 1
EOF2
sysctl --system
```

Y en Proxmox, en *Network → net0*: **IPv6: Static**, vacío, y tildá **Firewall**.

**Las reglas**, en el nodo, `/etc/pve/firewall/<ID del contenedor>.fw`:

```
[OPTIONS]
enable: 1
policy_in: DROP
policy_out: ACCEPT

[RULES]
IN SSH(ACCEPT) -source 192.168.1.0/24 # admin desde la LAN
OUT ACCEPT -dest 192.168.1.94 -p tcp -dport 11434 # Ollama
OUT DNS(ACCEPT) -dest 192.168.1.242 # DNS
OUT DROP -dest 10.0.0.0/8,172.16.0.0/12,192.168.0.0/16 # resto de la red local
```

El DNS es el `nameserver` de `/etc/resolv.conf` del contenedor; el DROP va último.

Para probarlo, desde el contenedor:

```bash
curl -s http://192.168.1.94:11434/api/version     # responde
curl -sI https://github.com | head -1             # HTTP/2 200
curl -m 3 -k https://<IP del nodo>:8006           # timeout: bloqueado
```

## Mantenimiento

**La página de administración:** entrando con un mail de `TUTTI_ADMINS`, arriba a la derecha aparece *Administración* (`https://tutti.hugavi.com/#/admin`). Muestra:

- las partidas en juego, con el apodo y el mail de cada uno, y las salas que esperan para empezar;
- las partidas jugadas hoy, esta semana, la pasada, este mes y el pasado, un gráfico por día, semana o mes, quiénes juegan y con qué reglas. Se cuentan desde la versión 0.3.0: antes no se guardaban;
- las categorías más jugadas, las más fáciles y las más difíciles, desde la versión 0.4.0;
- las palabras guardadas, para buscarlas, olvidarlas o bloquearlas. Una palabra bloqueada no vale en ninguna categoría, salvo en Insulto.

**Actualizar desde la página:** *Actualizar y reiniciar*, con *Instalar la versión nueva* tildado.

- Desde ese momento no se crean salas ni se empiezan partidas, y todos ven un aviso.
- Se espera a que terminen las partidas en juego (y 45 segundos más, para mirar el resultado). Si en una se desconectaron todos, se la espera 2 minutos. *Reiniciar ya, sin esperar* las corta.
- Las salas que esperan para empezar se pierden: viven en memoria.
- El servidor se cierra con el código 3 y systemd lo vuelve a levantar. Antes, `herramientas/actualizar.sh` hace `git pull` e instala. Si falla, vuelve a la versión anterior. El resultado se ve en la misma página.

Instala lo que esté en GitHub: primero hay que hacer el push.

**Si el contenedor ya estaba instalado con una versión anterior a la 0.3.0**, hay que prepararlo una sola vez, cuando no esté jugando nadie:

```bash
cd /opt/tutti-frutti/app && git pull
/opt/tutti-frutti/venv/bin/pip install -e ".[servidor]"
nano /etc/tutti-frutti.env      # agregar TUTTI_CF_EQUIPO, TUTTI_CF_AUD y TUTTI_ADMINS (pasos 3 y 4)
nano /etc/systemd/system/tutti-frutti.service      # agregar ExecStartPre=+… antes de ExecStart, y TimeoutStartSec=10min
systemctl daemon-reload
systemctl restart tutti-frutti
```

**Actualizar a mano**, desde la consola del contenedor y cuando no esté jugando nadie:

```bash
cd /opt/tutti-frutti/app && git pull
/opt/tutti-frutti/venv/bin/pip install -e ".[servidor]"
systemctl restart tutti-frutti
```

**Backups:** en Proxmox, *Datacenter → Backup*, con el contenedor `tutti-frutti`. Lo que vale la pena guardar está en `/opt/tutti-frutti/datos/`: `memoria.sqlite` (palabras juzgadas y bloqueadas) y `partidas.sqlite` (partidas jugadas, con los mails de los jugadores y lo que puso cada uno).

**Si algo falla:**

| Qué mirar | Comando |
|---|---|
| El juego | `journalctl -u tutti-frutti -f` |
| La última actualización | `cat /opt/tutti-frutti/datos/actualizacion.json` |
| El túnel | `systemctl status cloudflared`, o el estado del túnel en Zero Trust |
| ¿Responde adentro? | `curl -sI localhost:8000` |
| ¿Llega a Ollama? | `curl -s http://192.168.1.94:11434/api/tags` |
