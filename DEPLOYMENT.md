# OptiRutas | Publicación desde una cuenta propia

Base revisada [UDA-Proyectos, e1818e6](https://github.com/UDA-Proyectos/Optimizacion_Rutas_Python/tree/e1818e65493c073350ef2c735bc658c2ab3376a8). Esta guía no implica un despliegue realizado.

## Arquitectura y alcance

- El navegador carga la PWA React 19, TypeScript, Tailwind 4, Leaflet y Vite 8 desde Vercel. BrowserRouter requiere devolver index.html en rutas como /registro/google.
- El cliente y el inicio OAuth usan /api/v1 en el mismo origen. [Vercel](https://vercel.com/docs/rewrites) reenvía /api/* a FastAPI sin redirigir el navegador. La sesión JWT sigue en cookie HttpOnly, Secure en producción, SameSite=Lax, sin Domain. El service worker y las cachés compartidas deben excluir la API.
- Railway ejecuta Python 3.12, FastAPI, SQLAlchemy con psycopg y Google OR-Tools sobre un contenedor persistente. El punto de entrada es main:app. La API cubre autenticación, empresas, depósitos, clientes, incidencias, entregas, geocodificación, planificación y seguimiento. El motor en routing/ no cambia.
- PostgreSQL 16 administrado con copias de seguridad. OSRM calcula matrices y geometrías. Geoapify resuelve direcciones en la demo. Nominatim queda como opción para instancias compatibles. Siguen utilizándose teselas de OpenStreetMap, Google Fonts y enlaces a Google Maps. Google OAuth es opcional.
- El Dockerfile original compila también React y ejecuta migraciones al arrancar. Se conserva para el modo integrado. Railway usa Dockerfile.api, que solo empaqueta el backend. docker-compose.yml sirve para PostgreSQL y OSRM local opcional.
- FastAPI podría adaptarse a Functions. Las [restricciones de tamaño, duración y concurrencia](https://vercel.com/docs/functions/limitations), las dependencias nativas y el costo de iniciar el solver justifican mantener el contenedor. No se midió un paquete de Functions. PostgreSQL y la instancia de OSRM con datos persistentes seguirían requiriendo servicios aparte.

## 1. Preparar el código y los dominios

1. Verificá permisos de reutilización del equipo antes de publicar el código. La copia local conserva origin apuntando al repositorio académico. No hagas push allí. Después de autorizarlo, usá una copia Git propia permitida que incluya estos cambios. Importar el main original no los incorpora.
2. Elegí tu cuenta personal en Vercel y reservá el origen HTTPS definitivo de la app. En Railway prepará un servicio desde la raíz de la misma revisión con dominio HTTPS público para la API. Configurá variables antes del primer despliegue. Si el dominio de Vercel solo se confirma al crear el proyecto, fijá FRONTEND_URL con el dominio asignado antes de habilitar tráfico. Nunca uses comodines.
3. Para pruebas previas usá entornos separados con sus propios dominios, claves y datos. No apuntes previews de ramas a producción. Sin BACKEND_ORIGIN la configuración falla intencionalmente.

## 2. Datos y mapas

1. Creá una base PostgreSQL vacía, por ejemplo en Neon, en una región cercana a la API. Usá la URI directa del proveedor con TLS, usuario limitado a esa base con permisos de migración, contraseñas codificadas para URL y backups. No reutilices una base existente sin revisar alembic current, historial, copia y restauración. Hay migraciones históricas que retiran columnas. Nunca ejecutes pytest en ese servidor.
2. Para el portfolio académico usá OSRM público con OSRM_PUBLIC_DEMO=true. El cliente serializa solicitudes, deja 1,05 s entre intentos, limita el cache a 16 entradas y aplica una ventana de hasta 3 minutos. Reintenta solo una vez ante 502, 503 o 504. No reintenta 429. El User-Agent identifica el dominio. El servicio es compartido y no tiene SLA. Usá ubicaciones ficticias. El backend no divide matrices ni cambia las distancias cuando una coordenada no tiene ruta. Con 100 o 200 clientes, más el depósito, el servidor puede rechazar el pedido. Para una prueba con 200 clientes, bloques de hasta 50 orígenes y 50 destinos implicarían hasta 25 llamadas y más de 25 segundos incluso antes del cómputo y la latencia. [Política de OSRM](https://github.com/Project-OSRM/osrm-backend/wiki/Demo-server).
3. Creá un proyecto Geoapify Free y guardá su clave solo en Railway. El adaptador usa autocomplete y reverse. La API conserva el contrato anterior y el formulario permite seleccionar el punto en el mapa y escribir la dirección manualmente. Cada intento consume una reserva del contador atómico de PostgreSQL, que persiste al reiniciar y cambia de día a medianoche UTC. El valor predeterminado es 1200 solicitudes diarias para dedicar holgura a los créditos. El límite por usuario es 30 por minuto y la pausa global es de 260 ms más la duración de la petición. El cache en memoria tiene hasta 256 entradas y una vigencia máxima de 5 minutos. Con una cuota agotada, se devuelven resultados vacíos. [Geoapify Free](https://www.geoapify.com/pricing/).
4. Nominatim permanece disponible para instancias propias. La instancia pública carece de autocompletado en la app. Las teselas de OSM se solicitan al host oficial y se cargan al navegar el mapa. [Política de Nominatim](https://operations.osmfoundation.org/policies/nominatim/) · [Política de teselas](https://operations.osmfoundation.org/policies/tiles/).

## 3. Backend Railway

Usá la raíz del repositorio y railway.json. Comprobá que detecte Dockerfile.api, el [paso previo](https://docs.railway.com/guides/pre-deploy-command) alembic upgrade head y el healthcheck /api/v1/salud. No dupliques las migraciones en el comando de inicio. El contenedor lee PORT, ejecuta Uvicorn como usuario sin privilegios y no necesita el build frontend. /docs sigue disponible para diagnóstico y no reemplaza la autenticación de los endpoints privados.

| Variable | Valor en el entorno de la API |
| --- | --- |
| ENTORNO | produccion, predeterminado en Dockerfile.api |
| FRONTEND_URL | Origen exacto HTTPS asignado en Vercel, sin ruta ni barra final |
| DATABASE_URL | Obligatoria y secreta. URI Neon agrupada con TLS para FastAPI |
| DATABASE_URL_DIRECT | Obligatoria y secreta para Neon. URI directa con TLS de la misma base |
| GEOCODING_PROVIDER | Optativa, valor en esta demo geoapify |
| GEOAPIFY_API_KEY | Secreta. Requerida para sugerencias. Sin clave queda habilitada la carga manual |
| GEOAPIFY_DAILY_LIMIT | Optativa y pública. 1200 intentos diarios por defecto |
| OSRM_PUBLIC_DEMO | Obligatoria para OSRM público. true |
| JWT_SECRET_KEY | Secreto aleatorio exclusivo de este entorno, generado en privado y guardado en Railway |
| JWT_ALGORITHM / JWT_EXPIRE_MINUTES | HS256. Configurar 60 minutos para la demo (el valor predeterminado en código es 10080). |
| OSRM_BASE_URL / NOMINATIM_BASE_URL | Para la demo OSRM_BASE_URL=https://router.project-osrm.org. NOMINATIM_BASE_URL solo aplica cuando el proveedor es nominatim. |
| SOLVER_TIME_LIMIT_SEGUNDOS | 5 por defecto |
| GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET | Ambos o ninguno |
| GOOGLE_REDIRECT_URI | Dejar sin definir para derivarlo de FRONTEND_URL más /api/v1/auth/google/callback |
| GOOGLE_TIMEOUT_SEGUNDOS | 10 por defecto |

Generá la clave en una terminal privada con python -c "import secrets; print(secrets.token_urlsafe(48))". No la pegues en el repositorio, logs, chat ni variables VITE_. Para habilitar Google registrá la URI de retorno exacta del frontend en el proveedor y comprobá el flujo completo.

Desplegá la API y revisá los logs de Alembic. El endpoint de salud solo confirma que responde el proceso. Verificá también alembic current, acceso a PostgreSQL y operaciones autenticadas. CORS no impide peticiones directas de otros servidores. Los límites de registro, login y /api/v1/optimizar son globales por proceso. No se confía en un encabezado de IP que pueda aportar el cliente. El cupo de una optimización también cubre previsualización, confirmación y edición. El logout elimina la cookie de este navegador. Un JWT copiado sigue siendo válido hasta su expiración. Controlá costos, latencia, conexiones, errores y límites de CPU y memoria.

## 4. Frontend Vercel

1. En tu cuenta personal importá la copia autorizada. Root Directory = frontend. Framework = Vite. Node 22 actualizado. Install = npm ci incluyendo devDependencies. Build = npm run build. Output = dist.
2. Configurá únicamente BACKEND_ORIGIN para producción con el origen HTTPS público de FastAPI, sin /api ni parámetros. [vercel.ts](https://vercel.com/docs/project-configuration/vercel-ts) lo lee al construir las reglas. No definas VITE_API_URL en producción. No subas archivos .env ni secretos del backend.
3. Desplegá y comprobá desde el dominio de producción /api/v1/salud, /login, /registro, /registro/google, /manifest.webmanifest, sus iconos y /sw.js. Verificá que un error API responda JSON en vez de HTML y que las rutas React se puedan recargar.
4. Con datos de prueba autorizados comprobá registro, logout, login, /auth/me bajo /api/v1, persistencia tras recargar, creación de depósito y clientes, búsqueda de direcciones, optimización, geometría y visualización del mapa. Inspeccioná cookies, ausencia de caché API y rechazo de orígenes ajenos. Probá instalar la PWA en móvil, recargar sin conexión tras cargar online y recuperar la conexión. No se espera calcular rutas nuevas offline.

## 5. Verificación local y actualizaciones

Usá un PostgreSQL local exclusivo y desechable. El fixture tests/conftest.py crea otra base con sufijo _test, trunca tablas y las elimina al finalizar. Usá una URL de desarrollo simple sin parámetros con usuario local que pueda crear bases. Prepará .env local desde .env.example con clave nueva, ENTORNO=desarrollo y FRONTEND_URL=http://localhost:5174. Para Compose configurá POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB y POSTGRES_PORT de forma coherente con DATABASE_URL.

~~~sh
docker compose up -d postgres
uv sync --frozen --python 3.12
uv run alembic upgrade head
uv run alembic check
uv run ruff check .
uv run ruff format --check .
uv run python scripts/pruebas_locales.py -q
uv run uvicorn main:app --port 8000
~~~

En otra terminal desde la raíz:

~~~sh
cd frontend
npm ci
npx tsc -b
npm run lint
npm test
npm run build
npm run preview -- --host 127.0.0.1
~~~

El preview en 127.0.0.1:4173 reenvía /api al puerto 8000 local. Para desarrollo usá npm run dev en localhost:5174. Para verificar el contenedor con Docker disponible, ejecutá docker build -f Dockerfile.api -t optirutas-api . desde la raíz.

En cada actualización revisá cambios y dependencias, ejecutá los controles anteriores y probá primero en staging. Respaldá PostgreSQL, revisá el SQL de migración y mantené compatibilidad con la versión anterior. Publicá primero la API y después el frontend. Repetí la verificación antes de enlazar el portfolio. Ante fallas, volvé a la última revisión compatible en ambos servicios. No ejecutes downgrade automático ni restaures datos sin revisar las consecuencias.



## Cuotas y cuentas gratuitas

Referencias oficiales revisadas para esta preparación. Fecha de referencia 30/12/2026.

| Servicio | Condiciones y agotamiento |
| --- | --- |
| Vercel Hobby | Personal o no comercial. Proxy externo hasta 120 s. 100 GB de transferencia, 10 GB desde origen y 1 millón de solicitudes CDN incluidos. Si se supera una cuota, Vercel puede pausar el servicio. [Hobby](https://vercel.com/docs/plans/hobby) · [Límites](https://vercel.com/docs/limits) |
| Railway Free | USD 5 mensuales de uso, 0,5 GB RAM, 1 vCPU, una réplica configurada. Al agotar los créditos el servicio para hasta el ciclo siguiente. Un Trial sin verificar puede restringir tráfico saliente. Las conexiones o el tráfico periódico pueden impedir la suspensión. [Plan Free](https://docs.railway.com/pricing/free-plan) |
| Neon Free | 1 GB por proyecto, 100 CU-horas y 5 GB públicos mensuales. Suspende el compute tras 5 min sin consultas. Sin espacio fallan escrituras y agotar el egreso suspende el compute. [Planes Neon](https://neon.com/docs/introduction/plans) |
| Geoapify Free | 3000 créditos diarios, hasta 5 solicitudes por segundo, sin tarjeta. La cuota del proveedor es flexible. El contador local corta antes y se recomienda dedicar una clave y un proyecto a esta demo. [Planes Geoapify](https://www.geoapify.com/pricing/) |

Para publicar, revisá primero que los paneles indiquen Neon Free, Railway Free y Vercel Hobby. Creá la base y guardá las dos URI privadas. Prepará la clave de Geoapify Free. Importá el repositorio autorizado en Railway, configurá variables y reservá el dominio público del servicio. Importá frontend en Vercel, configurá BACKEND_ORIGIN y confirmá que FRONTEND_URL coincida con el dominio HTTPS que usarán los visitantes. Si algún proveedor exige tarjeta, suscripción o habilitar cobros por consumo, detené la configuración. Revisá uso de créditos y recuperación tras suspensión con datos de demostración. Los dos arranques en frío pueden acumular latencia.

### PENDIENTE DE EJECUCIÓN en Linux

Construí con `docker build --platform linux/amd64 -f Dockerfile.api -t optirutas-api .`. En una red local de pruebas con PostgreSQL 16 y mocks, ejecutá Alembic contra una base desechable y arrancá la imagen con `docker run --memory=512m --cpus=1 --env-file /ruta/qa.env -p 127.0.0.1:8000:8000 optirutas-api`. Ejecutá el script de benchmark montando scripts/medir_solver.py en /app/scripts/medir_solver.py y usando `--entrypoint python` con el mismo límite. Medí el contenedor completo con docker stats y confirmá ausencia de OOM, rechazo controlado de concurrencia y reinicio después de una conexión vencida. El proceso de Windows no mide el límite del contenedor.

## Archivos de esta preparación

Se retomó la copia independiente en main, con origin intacto y base e1818e6. La primera preparación ya incluía el proxy en frontend/vercel.ts, el cliente HTTP con URLs relativas en producción, Vite preview, el registro del service worker, el lockfile actualizado, la protección de cookies y CORS y la configuración inicial de Dockerfile.api, Railway, Alembic y SQLAlchemy.

La preparación gratuita amplió core/config.py, .env.example, .gitignore, db/sesion.py, alembic/env.py, Dockerfile.api y railway.json. El contador persistente se agregó en db/modelos.py y la revisión fca810de210a. Los clientes de mapas están en services/geoapify_client.py, services/nominatim_client.py y services/osrm_client.py. Los controles de tráfico están en services/limites.py, api/capacidad.py, main.py, api/routes.py, api/routes_rutas.py y api/routes_geocoding.py. En el frontend se ajustaron únicamente las atribuciones y el host de teselas en SelectorUbicacion.tsx, MapaRutaActiva.tsx y public/sw.js. Las pruebas están en tests/test_demo_gratuita.py y los comandos reproducibles en scripts/pruebas_locales.py y scripts/medir_solver.py.

### Medición local del optimizador

EJECUTADA con Python 3.12.16 y matrices sintéticas CVRP, semilla 42. Cada tamaño se ejecutó tres veces en procesos Windows independientes con FastAPI importado. El tiempo total medido incluye construcción de la matriz y solución, tras los imports.

| Clientes | Working set pico mediano / máximo MiB | Solver mediana / máximo s | Distancia sintética | Atendidos |
| --- | ---: | ---: | ---: | ---: |
| 10 | 102,4 / 102,7 | 5,04 / 5,07 | 922 | 10 |
| 50 | 103,0 / 103,5 | 5,04 / 5,05 | 1488 | 50 |
| 100 | 104,5 / 104,8 | 5,05 / 5,07 | 2034 | 100 |
| 200 | 107,4 / 107,4 | 5,04 / 5,05 | 2868 | 200 |

Se verificaron cobertura, no duplicación y capacidad. En las mediciones anteriores el pico se medía acumulado en un proceso y el caso de 50 usaba VRPTW. Las cifras no son directamente comparables ni representan memoria de un contenedor. Las pruebas existentes cubren CVRP y VRPTW.

### Verificación local del entorno

- EJECUTADA. PostgreSQL 16.16, base nueva optirutas_test_20261230. Upgrade de 12 revisiones, current en fca810de210a, check sin cambios detectados, downgrade de una revisión y nuevo upgrade. Se conserva la base.
- EJECUTADA. FastAPI por HTTP y Chrome mediante el proxy Vite local con red externa bloqueada. Registro, login, sesión, logout, depósitos, clientes, optimización con matriz simulada y recarga de PWA fuera de línea. Cero respuestas de API en el Cache Storage.
- EJECUTADA. Frontend con Node 22.15.0 y npm 11.3.0. Build, TypeScript, lint y seis pruebas pasaron. npm audit reportó cero vulnerabilidades. Vite avisó que el archivo principal supera 500 kB minificado.
- REVISIÓN ESTÁTICA. Imagen Python 3.12 slim, venv con uv.lock, código copiado con los nombres que usan los imports, usuario no root, PORT de Railway y un worker. El healthcheck no accede a PostgreSQL. Las sesiones de base usan pool pequeño y no hay un sondeo periódico para mantenerlo despierto.
- REVISIÓN ESTÁTICA. La búsqueda por firmas comunes de secretos en los archivos versionados y el historial local no encontró coincidencias. El clon es superficial. No se detectaron archivos .env activos en la copia revisada.
- PENDIENTE. Ejecución de la imagen Linux, comportamiento real de Neon con PgBouncer, reconexión tras suspensión, cookies a través del proxy de Vercel, Google OAuth con credenciales y comprobación real de proveedores. El límite de clientes de OSRM público está pendiente de verificación.

- EJECUTADA. Suite completa con pytest y bloqueo de red externa, 234 aprobadas (226 originales y 8 de producción), 4 advertencias. Tras los últimos cambios, la regresión focalizada con python scripts/pruebas_locales.py -q tests/test_produccion.py tests/test_demo_gratuita.py tests/test_osrm_client.py pasó 29 pruebas, incluidas 14 nuevas. Esta segunda corrida se solapa con la primera.

## Historial de la primera publicación personal y validación Linux

La autorizacion para publicar esta copia fue confirmada por su responsable. El README conserva el enlace al proyecto original y a SEDICI y acredita a los cinco autores. La exportacion inicial conserva los archivos de autoria y atribucion, y crea un historial Git independiente. El repositorio de trabajo conserva sus remotos e historial.

Comandos históricos del primer push. El repositorio ya existe y no hace falta repetirlos.

```powershell
.venv/Scripts/python.exe scripts/preparar_publicacion.py
Get-Content PUBLICACION.archivos.txt
Set-Location _publicacion
git init -b main
git add --all
git diff --cached --name-only
git diff --cached --check
git commit -m "Preparar copia academica de OptiRutas para demo"
git remote add origin https://github.com/nacho2323/NOMBRE-REPOSITORIO.git
git push -u origin main
```

La carpeta exportada se genera desde archivos existentes del arbol de trabajo y el listado Git. Excluye .git, los 60 archivos Solomon/Uchoa, configuraciones de agentes, especificaciones internas y el workflow automatico del repositorio original. Los benchmarks siguen en la copia local. Solo incorporarlos a la version publica con autorizacion especifica de redistribucion. Revisar el manifiesto y los archivos preparados antes del commit. Si se prepara otra exportacion, preservar la anterior y elegir una carpeta nueva.

Para evitar consumo facturable, usar un repositorio publico autorizado, runners estandar de GitHub, y confirmar que no hay planes o complementos pagos. Crear el repositorio personal vacio, sin inicializar archivos desde GitHub, antes de configurar origin. Los comandos de Git de esta seccion se ejecutan dentro de _publicacion.

En GitHub, tras el primer push autorizado a la rama por defecto, abrir **Actions**, seleccionar **OptiRutas Linux validation** y pulsar **Run workflow**. El proceso manual construye Dockerfile.api para linux/amd64, aplica Alembic contra PostgreSQL 16 desechable, ejecuta la API con 512 MiB sin swap adicional y 1 vCPU, y prueba registro, login, acceso protegido, logout, alta de deposito, alta de cliente, geocodificacion y optimizacion. El cliente de prueba reenvia explicitamente la cookie sobre HTTP interno y verifica los atributos Secure, HttpOnly y SameSite. La prueba HTTPS a traves de Vercel sigue pendiente.

La red interna de Docker impide acceso de los contenedores a los proveedores. Los mocks devuelven datos ficticios en memoria y el benchmark llama a OR-Tools directamente con matrices sinteticas para 10, 50, 100 y 200 clientes, en tres corridas por tamano. Se distingue de la prueba de una ruta chica por la API. Descargar el artefacto optirutas-linux-validation con tiempos, picos de memoria del proceso, contadores CPU y OOM del cgroup y estado del contenedor. El pico del cgroup incluye el servidor y los procesos de prueba. No publicar la demo hasta que el workflow termine correctamente.

En producción, POST `/api/v1/optimizar` y POST `/api/v1/rutas/optimizar` requieren sesión y permiso de planificación. El legado comprueba el permiso antes de aplicar su límite global de frecuencia o tomar el cupo del solver. En desarrollo conserva el uso anónimo. CORS por sí solo no sustituye la autenticación.


## Estado verificado para el próximo despliegue

Validación local del cambio de acceso al optimizador legado: 31 pruebas focalizadas de producción, límites de la demo y cliente OSRM aprobadas con red externa bloqueada. Se excluyó la prueba de cookies y CORS que requiere PostgreSQL local. Alembic reportó una sola revisión final, `fca810de210a`. Quedan pendientes la aplicación de migraciones en Neon y las pruebas desde los dominios definitivos.

La rama main de nacho2323/optirutas apunta a 3e91885. Las dos corridas de Actions pasaron en Linux amd64 con 512 MiB y 1 vCPU. La primera consumió 176,8 MiB de pico y la segunda 176,6 MiB. Ambas tuvieron cero OOM y 12 soluciones completas con matrices sintéticas. En la primera aparecía la advertencia de Node.js 20. La segunda usó 3e91885, checkout v7.0.1 y upload-artifact v7.0.2, fijados por SHA. Su job tiene cero anotaciones. [Primera corrida](https://github.com/nacho2323/optirutas/actions/runs/52790529086) · [Segunda corrida](https://github.com/nacho2323/optirutas/actions/runs/52895442685).

### Orden operativo

1. En Neon, crear una cuenta Free sin agregar tarjeta. En New Project elegir PostgreSQL 16 y una región cercana a la API. Usar la base vacía creada con el proyecto, o crear una nueva base en la rama de producción. En Connect seleccionar esa rama, base y rol con permisos de migración. Copiar la URI con Connection pooling activado a DATABASE_URL y, con el selector desactivado, copiar la URI directa a DATABASE_URL_DIRECT. Verificar que coincidan base y endpoint y conservar los parámetros de Neon, incluido sslmode=require. Revisar compute, storage y egreso en el panel Usage antes y después de la prueba.
2. Crear un proyecto Geoapify Free dedicado a la demo. Guardar GEOAPIFY_API_KEY solo en Railway. Verificar que el plan siga en Free y el contador local corte a 1200 intentos diarios o menos.
3. Crear o reservar el proyecto personal en Vercel Hobby y acordar su hostname definitivo. Si el panel combina importar y desplegar, postergar ese último paso hasta tener el backend. En Railway usar un proyecto Free y conectar el repositorio personal, rama main, con raíz / y configuración railway.json. Verificar que el servicio use Dockerfile.api, una réplica, un worker y PORT de Railway. Configurar la tabla de variables antes de promover el servicio y generar el dominio HTTPS incluido. Si el primer intento se dispara sin variables, completar la configuración antes de reintentar. Si la cuenta está en Trial limitado, comprobar el acceso saliente y la transición a Free sin tarjeta.
4. En Railway confirmar que el paso previo ejecuta alembic upgrade head con la URI directa y que /api/v1/salud responde 200. Verificar la base con alembic current y una operación autenticada sobre datos ficticios. El health check no mide conectividad a Neon. Revisar memoria y CPU en Metrics, créditos en Usage y latencia después de suspender Railway y Neon.
5. En Vercel configurar frontend, Vite, Node 22, npm ci, npm run build, dist y BACKEND_ORIGIN con el origen HTTPS de Railway. Publicar solo cuando FRONTEND_URL coincida con el hostname de producción de Vercel. Verificar el proxy con /api/v1/salud, la recarga de /login y el flujo de sesión HTTPS desde el dominio de Vercel.
6. Antes de enlazar el portfolio, verificar logout, persistencia después de un reinicio, aislamiento de dos cuentas, PWA y carga manual sin Geoapify. Probar OSRM solo con una ruta pequeña y ubicaciones ficticias. Validar que ninguna cuenta tenga tarjeta, upgrade ni extras facturables.
