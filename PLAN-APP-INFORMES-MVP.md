# Plan MVP · App de Informes SIWOL

App web en `ip.siwol.com.ar` (IP = Inteligencia Política) donde clientes con acceso piden informes de inteligencia política y reciben el dashboard HTML, generado en vivo con IA + búsqueda web real. Reutiliza el motor que ya existe (skill `siwol-panel-politico`).

## Contexto: tu web actual (revisada)
`siwol.com.ar` es un sitio estático de una sola página (HTML/CSS, sin framework, estética oscura `#070C17`/`#7BF542`, assets propios, formulario de contacto y CTA a WhatsApp). Implicancia clave: **la app NO toca tu web actual**. Vive aparte en el subdominio `ip.siwol.com.ar` y desde tu sitio solo agregás, cuando quieras, un enlace en el menú o en la sección Servicios ("Inteligencia Política →"). Cero riesgo para el sitio que ya funciona.

Paleta a reutilizar para que la app se sienta SIWOL: fondo oscuro, verde neón `#7BF542` de acento, más el cian `#00E5FF` que ya usan los informes. Logo y avatar disponibles en `siwol.com.ar/assets/`.

## Qué ya está hecho (el plano)
La skill `siwol-panel-politico` es el cerebro del backend:
- `SKILL.md` + `references/metodologia.md` → se convierten en el **prompt de sistema** que recibe la API de Claude.
- `assets/template.html` → es la **plantilla de salida**; el backend rellena el objeto `DATA` y devuelve ese HTML.
- `references/ejemplo.html` y el comparador → ejemplos de referencia (few-shot) para que el modelo copie estructura y tono.

Es decir: la lógica de qué medir, cómo etiquetar (Índice de Señal Digital) y cómo se ve el informe, ya está resuelta. Falta la "cáscara" web.

## Arquitectura del MVP (4 piezas)

1. **Frontend** (formulario en la web)
   - Campos: tipo de informe (Figura / Comparador / Tema-Encuesta), nombre(s) del sujeto o tema, período, notas opcionales.
   - Botón "Generar informe" → pantalla "Generando tu informe…" (barra de progreso honesta, 30s–2min).
   - Vista del informe terminado + botón descargar HTML + historial.

2. **Login (acceso de clientes)**
   - Recomendado: Google + magic-link por email. Sin contraseñas que gestionar.
   - Lista de clientes habilitados (vos das de alta el email). Cada cliente ve solo sus informes.

3. **Backend (orquestador)**
   - Recibe el pedido → arma el prompt con SKILL.md + metodologia.md → llama a la **API de Claude con web search** → recibe el objeto `DATA` (JSON) → lo inyecta en `template.html` → guarda y devuelve el HTML.
   - Valida que no queden marcadores sin reemplazar y que la firma (LinkedIn + siwol.com.ar) esté presente.

4. **Base de datos (liviana)**
   - Tablas: `usuarios` (email, plan, informes_restantes), `informes` (id, usuario, tipo, sujeto, html, fecha, fuentes), `uso` (tokens/costo por informe).

## Stack recomendado para el MVP
- **Next.js** (App Router): frontend + API en un solo proyecto. Despliegue simple.
- **Auth.js (NextAuth)**: login Google + magic-link.
- **Supabase** (Postgres + auth + storage) o Postgres gestionado: base de datos y guardado de informes.
- **API de Claude** (`claude-opus-4-x` o `sonnet`) con herramienta de **web search**: el motor.
- **Vercel**: hosting del subdominio `ip.siwol.com.ar`. En el DNS de siwol.com.ar se crea un registro CNAME `ip` → Vercel. Tu web actual en la raíz no se toca.

## Flujo de un pedido (resumido)
1. Cliente entra a `informes.siwol.com.ar`, inicia sesión.
2. Completa el formulario y envía.
3. Backend descuenta 1 informe de su cupo, lanza el job.
4. Claude busca en la web, calcula índices según la metodología, devuelve `DATA` JSON.
5. Backend rellena `template.html`, guarda el HTML y lo muestra.
6. Cliente ve el informe, lo descarga, queda en su historial.

## Fases de construcción

**Fase 0 — Decisiones y cuentas (vos)**
- Cuenta de API de Claude con crédito (clave para el backend).
- Acceso al DNS de siwol.com.ar para crear el subdominio.
- Cuenta de Vercel y de Supabase (gratuitas para empezar).
- Definir: ¿cuántos informes incluye cada cliente? ¿cobrás por informe o por mes?

**Fase 1 — Motor sin interfaz (lo más riesgoso primero)**
- Backend que recibe `{tipo, sujeto, periodo}` y devuelve el HTML del informe usando la API de Claude.
- Probarlo con Kicillof y con el comparador para confirmar que iguala la calidad de lo que generamos a mano.

**Fase 2 — Login y cupos**
- Alta de clientes por email, login Google/magic-link, descuento de cupo por informe.

**Fase 3 — Frontend e historial**
- Formulario, pantalla de carga, vista del informe, descarga, historial por cliente.

**Fase 4 — Pulido y lanzamiento**
- Subdominio en producción, branding SIWOL, pruebas con 2-3 clientes reales.

## Costos: stack 100% gratuito, único costo = API de Claude (ya la tiene Juan)
Decisión confirmada (jun 2026): el MVP se monta SIN pagar nada extra en herramientas.
- **API de Claude**: único costo real. Ya la tiene Juan. Cada informe consume tokens (texto + web search); ese gasto corre por su cuenta y ya está cubierto.
- **Vercel** (hosting): plan Hobby gratuito, alcanza para `ip.siwol.com.ar` con tráfico bajo.
- **Supabase** (base de datos + login + storage): plan free, suficiente para usuarios e informes al inicio.
- **Login** (Google / magic-link): gratis.
- **Subdominio**: gratis, el dominio siwol.com.ar ya es de Juan; solo se agrega un CNAME.
- Conclusión: con la API que ya tiene, cero pesos adicionales de infraestructura para arrancar. Se evalúan planes pagos solo si crece el volumen (problema de éxito, no de arranque).
- **Nota sobre "evitar pago al extremo"**: existen alternativas 100% self-hosted (SQLite, servidor propio) pero NO ahorran dinero al inicio (las capas free ya son gratis) y agregan mantenimiento. Recomendado quedarse en las capas gratuitas de Vercel + Supabase: gratis, sin mantenimiento, migrables después.

## Lo de pago/gratuito que SÍ hay que decidir (pero es otra capa)
No es sobre herramientas, es sobre **qué le cobra Juan al cliente** por los informes. Como cada informe cuesta tokens de Claude, la decisión es: ¿incluido en el servicio del cliente? ¿por informe? ¿cupo mensual? Se define tras medir el costo real de unos informes en la Fase 1.

## Riesgos y mitigaciones
- **Tiempo de generación**: mostrar progreso honesto, no prometer instantáneo.
- **Calidad variable del modelo**: usar el ejemplo de Kicillof como referencia (few-shot) y validar salida (sin marcadores, firma presente, fuentes citadas).
- **Costo descontrolado**: cupo por cliente + límite diario global.
- **Dato sensible (política)**: mantener SIEMPRE el etiquetado "Índice de Señal Digital" y la cita de fuentes, igual que en la skill.

## Lo que necesito de vos para arrancar a construir
1. Confirmar stack (Next.js + Supabase + Vercel + API Claude) o si preferís otra cosa.
2. Acceso al panel de DNS de siwol.com.ar (para crear el CNAME `ip`). La web actual queda intacta.
3. La definición de cupos/precio (puede ser provisoria).
Con eso puedo empezar por la Fase 1 (el motor) en una próxima sesión.

## Checklist de cuentas a crear (paso a paso)

Ninguna cuenta requiere tarjeta para el plan gratuito. NUNCA hace falta compartir contraseñas ni tokens con nadie: las claves se pegan directo en los paneles.

### 1. Vercel (hosting de la app)
1. Entrar a vercel.com → "Sign Up".
2. Registrarse con GitHub (recomendado) o con email. Si no tenés GitHub, creá una cuenta en github.com primero (también gratis); facilita el despliegue.
3. Elegir el plan **Hobby** (gratis). No pide tarjeta.
4. Listo. No hay que configurar nada más hasta el momento de publicar.
- Para esta etapa (Fase 1, el motor): NO se necesita nada de Vercel todavía.
- Al publicar: solo tener la cuenta creada. El subdominio y las variables de entorno (clave API Claude, conexión Supabase) se cargan juntos, Juan las pega en el panel.

### 2. Supabase (base de datos + login + storage)
1. Entrar a supabase.com → "Start your project".
2. Registrarse con GitHub o email.
3. Crear un proyecto nuevo (plan **Free**): elegir nombre (ej. `ip-siwol`), una contraseña de base de datos (guardarla), y región (la más cercana, ej. São Paulo).
4. De ahí salen 2 datos de conexión (URL del proyecto + API key) que se usan en el backend. Se copian al panel de Vercel, no se comparten en el chat.

### 3. API de Claude
- Ya la tiene Juan. Solo hay que tener la clave a mano para pegarla como variable de entorno al publicar.

### 4. DNS de siwol.com.ar
- Acceso al panel donde se administra el dominio (donde se compró/gestiona).
- Al publicar se agrega un registro CNAME: nombre `ip`, valor el que indique Vercel. La web raíz no se toca.

### Qué NO se necesita nunca
Contraseñas, tokens de acceso, ni claves de cuenta de Vercel/Supabase/GitHub. El despliegue a producción lo hace Juan desde su cuenta (un par de clics) con guía paso a paso.

## Integración con la web actual (cuando quieras)
- Agregar en el menú de `siwol.com.ar` un ítem "Inteligencia Política" → `https://ip.siwol.com.ar`.
- Opcional: una tarjeta nueva en la sección Servicios presentando el producto.
- Como tu sitio es estático, esto es editar el HTML y subir; no requiere rehacer nada.
