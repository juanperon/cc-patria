<?php
/**
 * SIWOL · Panel Presidenciables 2027 — Configuración del updater
 * CAMBIÁ EL TOKEN antes de subir. Es la clave para disparar el updater por URL.
 */

// Token secreto: updater.php?token=ESTE_VALOR
define('SIWOL_TOKEN', 'cambia-este-token-por-uno-largo-y-unico');

// Carpeta de datos (relativa a este archivo)
define('SIWOL_DATA_DIR', __DIR__ . '/data');

// Días de histórico a conservar
define('SIWOL_HISTORICO_DIAS', 90);

// Pausa entre llamadas a GDELT (segundos). Su API exige 1 request cada 5s.
define('SIWOL_GDELT_SLEEP', 6);

// Timeout por request HTTP (segundos)
define('SIWOL_HTTP_TIMEOUT', 25);

// ---------- Capa de inteligencia (API de Claude / Anthropic) ----------
// Si la key está vacía, el updater saltea los insights y el panel oculta la sección.
// SEGURIDAD: no subas este archivo a repos públicos. Si la key se filtra, rotala en console.anthropic.com.
define('SIWOL_ANTHROPIC_KEY', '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');
define('SIWOL_ANTHROPIC_MODEL', 'claude-haiku-4-5');
define('SIWOL_ANTHROPIC_MAX_TOKENS', 1600);
// Cuántas figuras del top reciben análisis de tema dominante (cada una suma una llamada GDELT de ~6s)
define('SIWOL_INSIGHTS_TOP', 5);
