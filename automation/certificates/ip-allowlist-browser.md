# Actualización alternativa de IP de API mediante Edge

Autorización: el usuario pidió el método alternativo por el panel web el 27/12/2026. Administrar solo la IP de salida actual de pi5 en el primer campo. No abrir rangos ni retener IP antiguas. Método provisional hasta que soporte confirme una interfaz estable.

Revisión 28/12/2026: soporte confirma que la lista API no admite DDNS y está orientada a IP fija. El usuario decide conservar este procedimiento. No interpretar esa respuesta como orden de pausar la tarea, contratar una IP fija ni modificar permisos.

## Comprobación

Desde `D:\ia-workspace\chatgpt\homelab`, ejecutar con las herramientas de terminal:

```text
C:\Users\aalva\Documents\Codex\ia-workspace-runtime\speakr-pc\venv\Scripts\python.exe -X utf8 work\subnet-20261121\remote_host.py pi5 work\dondominio-api-request\ip-check-remote.py --new
```

El transporte SSH verifica la huella de pi5. El script remoto consulta dos fuentes HTTPS de IPv4 pública y exige coincidencia y dirección global unicast. Lee solo su estado, y comprueba la API autenticada cuando la IP coincide. Nunca exporta el Secret. La IP del PC, del navegador, de DNS o una IP escrita en el chat no sustituyen esa comprobación.

- `unchanged` y `api_checked=true`: finalizar sin abrir el navegador ni avisar rutinariamente.
- `update_required`: continuar con `desired_ip` y `recorded_allowed_ip` obtenidos en esta ejecución.
- Error, desacuerdo de fuentes, SSH inaccesible o respuesta ambigua: no modificar el panel; informar del bloqueo.

## Cambio por el panel normal

Usar exclusivamente las herramientas de navegador/CUA documentadas para Edge habitual (browser 3). No leer cookies, perfiles, red interna ni endpoints no publicados desde scripts. No crear un navegador headless ni guardar contraseña o sesión en pi5.

1. Abrir o reutilizar https://www.dondominio.com/admin/account/api/304864-AAAU/ y obtener estado actual después de cargar. Si aparece el formulario de login normal, intentar una sola vez iniciar sesión mediante el autocompletado de la credencial de DonDominio guardada por el usuario en Edge, según el apartado siguiente. Si no está disponible o requiere MFA/CAPTCHA/Windows Hello, detenerse e informar. No eludir controles ni pedir que pegue contraseñas en el chat.
2. Leer el enlace IP permitidas; abrir su formulario normal y observar ambos campos. Si IP1 ya es `desired_ip`, no guardar otra vez: cerrar/cancelar y verificar API. Si IP1 es `recorded_allowed_ip`, sustituirla por `desired_ip`. Si IP1 tiene otro valor, detenerse: podría ser una edición del usuario. Mantener IP2 exactamente como esté; si ya contiene desired_ip o hay ambigüedad, detenerse y explicar.
3. Antes de guardar, comprobar en DOM visible que IP1 es exactamente la IP consensuada y que IP2 se conserva. Guardar con el botón Modificar en otra llamada, y verificar el resultado visible. Recargar y volver a observar el valor persistido. No tocar API Password, usuarios, saldo, contratos ni DNS.
4. Verificar de nuevo las fuentes de IP y el acceso API desde pi5, y solo entonces registrar el nuevo estado:

```text
C:\Users\aalva\Documents\Codex\ia-workspace-runtime\speakr-pc\venv\Scripts\python.exe -X utf8 work\subnet-20261121\remote_host.py pi5 work\dondominio-api-request\ip-confirm-remote.py --new
```

`confirm` no permite registrar una IP hasta que las dos fuentes y el `tool/hello` autenticado coincidan. Si tarda en propagarse, hacer como máximo tres comprobaciones separadas unos 30 segundos, sin bloquear una llamada más de 60 segundos. Si sigue fallando, conservar el estado anterior e informar. En la siguiente ejecución, si el panel ya contiene la deseada, solo verificar y confirmar.

5. Comunicar un cambio realizado o bloqueo real, sin secretos. Sin cambios, guardar silencio. Mantener la documentación del homelab y el contexto al registrar avances. No detener este mantenimiento al completar el primer cambio: continúa hasta que el usuario lo pause o lo reemplace por un mecanismo oficial.

## Límites

La tarea local de Codex necesita PC disponible, acceso SSH a pi5, Edge conectado y sesión válida o autocompletado utilizable de DonDominio. Consume la cuota actual de Codex; no usa una API de pago nueva. Comprobación cada hora al minuto 05, antes de las ventanas de renovación de las 03:17 y 15:17 Madrid cuando el equipo esté disponible. No garantiza evitar todo fallo transitorio: un cambio entre la comprobación y el CronJob, PC apagado, credencial no disponible o verificación adicional puede retrasar la actualización.

No se simula un cambio de IP real ampliando la lista: se prueban los guardas con mocks y la comprobación real sin cambios. No confundir la prueba sin cambios con una recuperación real desde otro origen.

## Login por autocompletado de Edge (verificado el 27/12/2026)

El usuario pidió que la tarea haga login sola. Usar únicamente la credencial guardada por el propio usuario para el origen HTTPS exacto `www.dondominio.com`, a través del formulario normal y controles de autocompletado que exponga el navegador.

- Comprobar dominio y ausencia de aviso TLS antes de interactuar. Si ya hay sesión válida, continuar sin cerrar sesión.
- En el formulario normal, enfocar el campo y seleccionar la sugerencia de DonDominio si está expuesta mediante CUA. Comprobar que hay usuario y contraseña oculta rellenados, sin revelar ni imprimir el valor de contraseña ni acceder a él con scripts. Si no hay autocompletado accesible, informar; no improvisar otra vía de obtención de contraseña.
- Si una sugerencia o panel emergente tapa el formulario, el usuario autoriza descartarlo con un clic normal en un punto seguro y observado de la página, por ejemplo el texto del título Iniciar sesión (no el botón). Obtener estado fresco y usar un destino semántico vigente, sin reutilizar índices obsoletos. Después comprobar el formulario y enviar con el botón en una llamada separada. Si Edge rechaza el propio control por una interfaz de extensión, no usar canales alternativos, perfiles o comandos para eludirlo; se puede reanudar cuando el control normal vuelva a estar disponible. No afirmar que un clic posterior causó el desbloqueo si no se ha observado esa relación.
- Orden normal probado sin bloqueo: desde portada con botón Área de cliente observado, abrir ese botón y hacer después el clic de descarte en el texto del título Iniciar sesión, usando localizadores semánticos del formulario conocido. Obtener entonces estado fresco; solo si hay usuario y contraseña oculta autocompletados, enviar con el botón Iniciar sesión en otra llamada. El 27/12 se repitió desde logout confirmado hasta dashboard sin rechazo de automatización ni intervención del usuario. No se observó por separado la apertura del popup entre ambos clics: esto demuestra una ejecución sin bloqueo con esa secuencia, no que la extensión no pueda bloquear en otra ocasión. Si cualquier acción es rechazada por el navegador, respetar el rechazo y no cambiar de canal para eludirlo.
- Hacer un solo intento con el botón Iniciar sesión. Después verificar que vuelve al panel de API correcto y muestra Estado del acceso Activo antes de cambiar IP.
- En formularios dinámicos, preferir localizadores semánticos sobre índices AX numéricos. La última revisión observó el texto del título Iniciar sesión en un DIV y otro elemento con el mismo texto que sí era botón: distinguirlos en DOM fresco y clicar únicamente el título no interactivo para descartar sugerencias. Verificar de nuevo usuario autocompletado/contraseña oculta y pulsar el botón en una llamada separada. No asumir que un índice antiguo sigue apuntando al título.
- Si una acción informa `stale or missing` o `Detached while handling command`, su resultado es desconocido: no repetir el envío ni asumir que falló. Inspeccionar la misma pestaña con las APIs documentadas; si su identificador quedó obsoleto, listar pestañas y obtenerla de nuevo desde el mismo navegador. Comprobar si la acción ya tuvo efecto antes de continuar. Una recuperación técnica como máximo por acción. Esto no autoriza recuperarse de un rechazo de seguridad, una interrupción del usuario ni un bloqueo de la extensión: en esos casos detenerse sin cambiar de canal.
- Tras pulsar Iniciar sesión, una lectura AX inmediatamente sin cambios no prueba fallo del login. Consultar después una instantánea DOM o el destino visible para reconocer navegación asíncrona; no pulsar otra vez el botón. Rechazo de credenciales, CAPTCHA, MFA o resultado ambiguo persistente requieren detenerse y avisar.
- Detenerse ante MFA, CAPTCHA, desbloqueo de Windows, error de credenciales o cuenta inesperada. No desactivar protecciones, repetir intentos para probar claves ni pedir secretos en el chat.
- Está bloqueado el control automatizado de páginas internas del gestor de contraseñas de Edge. No intentar acceder por otra URL interna, ventana nativa, archivos de perfil, cookies, CDP o base de datos. El formulario público normal con autocompletado constituye la alternativa; no extraer la contraseña del almacén.
- No guardar contraseña del panel en Git, prompt, conocimiento, Kubernetes ni pi5. La API Password no sirve para login del panel y no debe reutilizarse.

Prueba real completada el 27/12/2026 después de que el usuario guardara la credencial y cerrara un popup de extensión que bloqueaba la automatización. Se partió del formulario público sin sesión autenticada, con usuario autocompletado y contraseña oculta. Un clic en Iniciar sesión abrió el dashboard autenticado y después el panel API mostró Estado del acceso Activo e IP autorizada. No se leyó, extrajo ni copió la contraseña, y no se accedió al gestor interno. No hizo falta MFA/CAPTCHA/Windows Hello en este intento; podrían aparecer en otro acceso y requerir intervención. No se cambiaron IP, DNS, certificados ni configuración de seguridad durante la prueba. No se cerró una sesión válida para forzarla: ya se estaba en la portada sin sesión autenticada comprobada.
