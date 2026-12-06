# Proveedores de IA gratuitos

## Selección para JARVIS

El fallback usa una sola solicitud a la vez y solo puede seleccionar Gemini,
OpenRouter con variantes gratuitas y Ollama. El orden se puede cambiar en Ajustes.
No se ejecuta ensemble ni se habilitan proveedores de pago automáticamente.

| Orden recomendado | Servicio | Fundamento y límites | Privacidad y precauciones |
| --- | --- | --- | --- |
| 1 | Gemini API, `gemini-3.8-flash` | Google documenta entrada y salida sin cargo en el nivel Free, contexto de 1.048.576 tokens, visión y function calling. Las cuotas exactas dependen del proyecto y pueden cambiar. | Google indica que los datos del nivel Free pueden utilizarse para mejorar productos. JARVIS exige confirmar que el proyecto no tiene facturación habilitada; esa condición no se puede detectar automáticamente desde la API key. |
| 2 | OpenRouter, `openrouter/free` o modelos `:free` | JARVIS consulta el catálogo público y solo acepta variantes con precio de entrada y salida igual a cero. La documentación vigente publica 20 solicitudes/min y 50/día si se compraron menos de $10 en créditos; la cuota diaria aumenta a 1.000 para quienes compraron al menos $10. | Cada modelo gratuito puede cambiar de disponibilidad o proveedor subyacente. No se envían solicitudes a modelos de pago. Revisar la política de datos del modelo elegido. |
| 3 | Ollama | Fallback local sin costo por solicitud, limitado por el hardware y los modelos instalados. | El prompt permanece local. El modelo debe estar instalado y disponible en Ollama. |

### Opciones no incluidas en el fallback

- **Cerebras:** su documentación describe $5 promocionales que requieren método de
  pago verificado y vencen a los 30 días; no es una cuota gratuita recurrente.
- **Groq:** el plan Free de $0 existe, pero el modelo configurado
  (`qwen/qwen3.8-27b`) tiene precio publicado de $0,80/M tokens de entrada y
  $4/M de salida. No se verificó un modelo de chat gratuito de uso recurrente;
  por eso Groq queda fuera del fallback y no se envían solicitudes allí.
- **Cloudflare Workers AI, Mistral API, DeepSeek API, OpenAI API, Anthropic API y
  NVIDIA NIM:** no se incluyen porque esta configuración no verificó una cuota
  recurrente gratuita que cumpla el requisito de no usar créditos temporales ni
  planes de pago. Sus credenciales heredadas pueden permanecer guardadas, pero el
  fallback no las utiliza.
- **JARVIS LIVE:** el modo en tiempo real se limita a Gemini Live (`gemini-3.8-live`)
  tras la misma confirmación de cuenta Free. El selector de OpenAI Realtime queda
  deshabilitado y el backend rechaza ese proveedor; el adaptador permanece en el
  código para no afectar sus pruebas existentes.
- **Benchmark:** no se hicieron llamadas reales a cuentas del usuario. La latencia
  mostrada en JARVIS se calcula con solicitudes reales de esa instalación; no se
  presentan cifras comparativas inventadas.

## Comportamiento del fallback

- Cada proveedor cloud requiere credencial local; Gemini además requiere
  confirmación explícita de que el proyecto usa el nivel gratuito.
- Se conserva el historial antes de cambiar de proveedor. Un mensaje del usuario
  se agrega una sola vez; una solicitud no se vuelve a intentar después de ejecutar
  una herramienta.
- Cada proveedor tiene timeout configurable, un reintento transitorio limitado,
  cooldown exponencial y prueba de recuperación. Tras el cooldown, el principal se
  vuelve a intentar en una solicitud posterior.
- Los errores técnicos se registran en la consola/log interno. El chat recibe una
  respuesta breve y no revela proveedor, código HTTP ni cambio de ruta.
- Las claves nunca forman parte de la configuración JSON ni de la respuesta del
  endpoint de ajustes; se guardan mediante el almacén local de credenciales.

## Actualización del catálogo OpenRouter

El botón **Actualizar modelos gratuitos** vuelve a consultar el endpoint público de
modelos. Filtra por identificador terminado en `:free` y precio cero en entrada y
salida. Esto actualiza el catálogo de modelos disponibles, pero no equivale a volver
a ejecutar una investigación independiente de precios, privacidad o benchmarks de
todos los proveedores.

## Fuentes oficiales consultadas

- [Gemini models](https://ai.google.dev/gemini-api/docs/models/gemini-3.8-flash)
- [Gemini API pricing](https://ai.google.dev/gemini-api/docs/pricing)
- [Gemini Live model and pricing](https://ai.google.dev/gemini-api/docs/models/gemini-3.8-live)
- [Groq plans](https://console.groq.com/settings/billing/plans)
- [Groq models](https://console.groq.com/docs/models)
- [Groq Qwen model pricing](https://console.groq.com/docs/model/qwen/qwen3.8-27b)
- [Groq rate limits](https://console.groq.com/docs/rate-limits)
- [OpenRouter free-model limits](https://openrouter.ai/docs/api_reference/limits)
- [OpenRouter model catalog](https://openrouter.ai/models)
- [Cerebras rate limits and Free Trial terms](https://inference-docs.cerebras.ai/support/rate-limits)

Las condiciones comerciales y los catálogos cambian. Confirmá el plan y sus límites
en la consola del proveedor antes de guardar sus credenciales.
