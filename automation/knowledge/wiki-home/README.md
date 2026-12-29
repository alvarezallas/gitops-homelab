# Portada de conocimiento BearsFamily

Bloque personalizado Lit para Wiki.js 3.13.0. Instalado el 29/12/2026 en
`https://wiki.bearsfamily.es/mapa`; la página existente `home` redirige a `/mapa`.

## Comportamiento

- Red neuronal 3D por proyecto: coordenadas tridimensionales estables, proyección en perspectiva,
  orden por profundidad y brillo. Canvas 2D local para dibujar la escena, sin dependencias WebGL/CDN.
- Giro mediante arrastre o flechas; zoom por rueda, botones y teclado; centrado y giro automático
  con pausa. Los núcleos representan proyectos, las neuronas documentos y las sinapsis enlaces
  existentes. Las ramas desde el centro y cada proyecto representan pertenencia.
- Búsqueda sin distinguir tildes, enlaces reales en el listado y selección directa sobre el gráfico.
- Animación limitada a unas 30 imágenes/s; se detiene fuera de pantalla/en pestaña oculta y
  respeta movimiento reducido. Los pulsos luminosos son decoración, no actividad real de agentes.
- Documentación vigente por defecto; casilla explícita para incluir versiones históricas.
- Se actualiza cada 60 segundos mientras la pestaña es visible, al recuperar foco y manualmente.
- Consume `API_CLIENT.get(sites/<site>/tree/graph)` con la sesión del visitante.
  No contiene credenciales, no usa servicios externos y no amplía permisos sobre documentos.
- Omite borradores, redirecciones, las páginas `home`/`mapa` y el índice técnico `knowledge/`.
- El listado permite navegar con teclado y pasa debajo del gráfico en pantallas pequeñas.
- En escritorio (ancho superior a 900 px y alto mínimo 600 px) el bloque mide el espacio
  real del contenedor de artículo, descontando cabeceras, padding y pie de Wiki.js.
  La escena ocupa el alto restante sin scroll exterior. La lista usa páginas de tamaño
  calculado según su altura: se conserva acceso a todas las guías sin scroll interno.
  En móvil mantiene el diseño vertical.

## Fuentes y compilación

`block-bearsfamily-graph/` contiene el código original. `test-model.mjs` prueba filtros,
rutas, relaciones y coordenadas; ejecutarlo con Node desde este directorio.
El archivo `package.json` define `type: module` para esas pruebas.

El paquete listo para importar es `block-bearsfamily-graph.wkblock`. Se compiló con
Node 26.13.0 usando el empaquetador oficial de Wiki.js:

1. Clonar `https://github.com/requarks/wiki.git`, etiqueta `3.13.0`, commit
   `37e6062c2b10a63473e137f5e9c24add90f68a86`, en un directorio de compilación independiente.
2. Conservar `blocks/` y `backend/package.json` de esa misma revisión. Copiar el bloque
   al directorio `blocks/block-bearsfamily-graph`.
3. En ese sandbox, sustituir `blocks/package.json` por `build-package.json` y usar
   `build-package-lock.json` como `blocks/package-lock.json`. Ejecutar `npm ci` allí.
4. En Windows, normalizar separadores con `id = id.replaceAll('\\', '/')` al inicio de
   `manifestPlugin.transform` en `blocks/rollup.config.mjs`, y usar
   `file.replaceAll('\\', '/').split('/')` en las dos construcciones de `fileParts`.
   Evita nombres de salida con barras invertidas y manifiestos ausentes.
5. Desde `blocks/`, ejecutar `npm run package -- block-bearsfamily-graph`.
   Resultado: `packages/block-bearsfamily-graph.wkblock`.

Documentación oficial: https://docs.js.wiki/dev/blocks y https://docs.js.wiki/admin/blocks.

## Instalación, actualización y vuelta atrás

La importación nativa está en Administración → Content Blocks → Import. También admite
POST `/_api/sites/<site>/blocks/import` con el paquete binario y una sesión administradora.
Reimportar la misma clave actualiza el bloque personalizado. Después recargar la página.
Nunca editar directamente la base de datos ni relajar CSP para este componente.

`install-preview.py` registra la primera instalación, crea `/mapa` y añade únicamente
lectura EXACT de `home` y `mapa` al grupo Users, preservando las reglas previas e invitados
sin acceso. Su guarda exige la redirección anterior `/homelab/readme`: no es un instalador
para ejecutar ciegamente después de la activación. `activate.py` activa `/mapa` una vez
verificada la vista previa. Se ejecutaron en pi5 mediante el transporte SSH autorizado.

Las copias de las páginas y reglas originales, más `deployment.json`, están solo en
`/var/lib/homelab-apps/knowledge/private/wiki-home/`, con permisos privados. El paquete se
subió a `/home/alvarense/.cache/wiki-home/block-bearsfamily-graph.wkblock`.
Para revertir la portada basta restaurar el campo `target` de la página redirect `home`
a `/homelab/readme` desde Wiki.js. No borrar páginas ni restaurar grupos completos sobre
modificaciones concurrentes. El bloque instalado persiste en el almacenamiento normal
de Wiki.js y requiere la misma política de copias del servicio.

## Validación realizada

Versión instalada 1.2.0, ajuste a pantalla del 29/12/2026. `upgrade.py` reimporta el bloque
sin modificar permisos ni portada; guarda una copia privada del paquete 1.0.0 para revertir.
Pruebas del modelo, distribución 3D y perspectiva aprobadas; importación y render nativos correctos. Edge confirmó entrada
por `/` a `/mapa`, 17 proyectos y 103 documentos actuales en esa comprobación, búsqueda
Homelab, histórico opcional, apertura de guía, zoom/restablecer y diseño móvil a 390 px.
Petición al grafo sin sesión rechazada. Invitados conservados sin permisos y ningún secreto
incluido en el bloque. Las cifras se calculan al consultar y no son un inventario fijo.
