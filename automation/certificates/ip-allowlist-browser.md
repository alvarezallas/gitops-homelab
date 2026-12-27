# Actualización alternativa de IP de API mediante Edge

Autorización: el usuario pidió el método alternativo por el panel web el 27/12/2026. Administrar solo la IP de salida actual de pi5 en el primer campo. No abrir rangos ni retener IP antiguas. Método provisional hasta que soporte confirme una interfaz estable.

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

1. Abrir o reutilizar https://www.dondominio.com/admin/account/api/304864-AAAU/ y obtener estado actual después de cargar. Si requiere login/MFA/CAPTCHA, detenerse e informar al usuario; no eludir controles ni pedir que pegue contraseñas en el chat.
2. Leer el enlace IP permitidas; abrir su formulario normal y observar ambos campos. Si IP1 ya es `desired_ip`, no guardar otra vez: cerrar/cancelar y verificar API. Si IP1 es `recorded_allowed_ip`, sustituirla por `desired_ip`. Si IP1 tiene otro valor, detenerse: podría ser una edición del usuario. Mantener IP2 exactamente como esté; si ya contiene desired_ip o hay ambigüedad, detenerse y explicar.
3. Antes de guardar, comprobar en DOM visible que IP1 es exactamente la IP consensuada y que IP2 se conserva. Guardar con el botón Modificar en otra llamada, y verificar el resultado visible. Recargar y volver a observar el valor persistido. No tocar API Password, usuarios, saldo, contratos ni DNS.
4. Verificar de nuevo las fuentes de IP y el acceso API desde pi5, y solo entonces registrar el nuevo estado:

```text
C:\Users\aalva\Documents\Codex\ia-workspace-runtime\speakr-pc\venv\Scripts\python.exe -X utf8 work\subnet-20261121\remote_host.py pi5 work\dondominio-api-request\ip-confirm-remote.py --new
```

`confirm` no permite registrar una IP hasta que las dos fuentes y el `tool/hello` autenticado coincidan. Si tarda en propagarse, hacer como máximo tres comprobaciones separadas unos 30 segundos, sin bloquear una llamada más de 60 segundos. Si sigue fallando, conservar el estado anterior e informar. En la siguiente ejecución, si el panel ya contiene la deseada, solo verificar y confirmar.

5. Comunicar un cambio realizado o bloqueo real, sin secretos. Sin cambios, guardar silencio. Mantener la documentación del homelab y el contexto al registrar avances. No detener este mantenimiento al completar el primer cambio: continúa hasta que el usuario lo pause o lo reemplace por un mecanismo oficial.

## Límites

La tarea local de Codex necesita PC disponible, acceso SSH a pi5, Edge conectado y sesión válida en DonDominio. Consume la cuota actual de Codex; no usa una API de pago nueva. Comprobación cada hora al minuto 05, antes de las ventanas de renovación de las 03:17 y 15:17 Madrid cuando el equipo esté disponible. No garantiza evitar todo fallo transitorio: un cambio entre la comprobación y el CronJob, PC apagado o sesión caducada puede retrasar la actualización.

No se simula un cambio de IP real ampliando la lista: se prueban los guardas con mocks y la comprobación real sin cambios. No confundir la prueba sin cambios con una recuperación real desde otro origen.
