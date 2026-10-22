# Presupuesto DESAB

Herramienta integral de presupuesto: estado de resultados, situación patrimonial y flujo de fondos **mes a mes, por entidad y consolidados**, optimizados por EVA dentro del apetito de riesgo, con **reglas de decisión** y **control contra lo real** con un botón.

Preparado por JPR Consulting · Juan Pablo Rossi.

## Cómo se usa (en 5 pasos)

1. **Actualizar** (arriba a la derecha): trae lo real de la base del ERP (sólo lectura). Tarda 3 a 5 minutos y se puede seguir trabajando.
2. **Versiones → Nuevo presupuesto desde lo real**: arma el presupuesto del ejercicio con el último ejercicio cerrado como base (venta y margen por plaza y rubro, estructura cuenta por cuenta, días de cobro, inventario y proveedores de cada mes, dotación estimada).
3. **Supuestos**: se corrigen crecimiento, márgenes, días, dotación (personas y costo por persona), gastos y palancas. «Recalcular» muestra el efecto sin guardar; «Guardar» lo deja en la versión con el motivo.
4. **Optimizar** (en Versiones): activa las palancas que crean valor desde el mes siguiente, ajusta el fijo de cada negocio a su tope y, si hace falta, recorta las áreas centrales hasta entrar en el apetito de riesgo. Crea una versión nueva. **Aprobar** la congela.
5. **Control**: cada mes, después del cierre del día 21, «Actualizar» compara lo real con la versión elegida y explica las variaciones. RR.HH. carga la dotación real para separar el efecto dotación del costo por persona.

## Pestañas

| Pestaña | Qué muestra |
|---|---|
| Resumen | Indicadores del año, gráfico mes a mes, apetito de riesgo y límites operativos, valor de cada palanca |
| Estados | Resultados, situación patrimonial, flujo de fondos (indirecto y directo) e indicadores por mes; presupuesto, real o diferencia |
| Entidades | EVA de cada plaza y negocio (con su estructura central y su capital), tope de estructura fija, recorte y brecha estratégica; áreas con su estructura y dotación. Al tocar una fila: dotación por puesto y cada cuenta mes a mes |
| Reglas de decisión | Precios, ventas, estructura, personal, escalones con disparador, crédito, inventario, proveedores, caja, financiamiento, dividendos y riesgo; piso de precio por plazo y grado |
| Riesgo | Monte Carlo del año: los siete límites del apetito de riesgo y la distribución del EVA |
| Supuestos | Todo lo editable |
| Control | Qué pasó y por qué, puente de caja, capital de trabajo, desvíos por entidad y cuenta, margen (volumen, mezcla, margen), estructura (presupuesto flexible), dotación real |
| Versiones | Alta, optimización, duplicado, aprobación, borrado e historial de cambios |

**Excel** descarga el presupuesto completo (estados, entidades, detalle por cuenta y mes, dotación, reglas, piso de precios, apetito de riesgo, control y supuestos).

## Cómo calcula

- **Venta** por negocio y rubro = venta del ejercicio base × (1 + crecimiento) × estacionalidad (promedio de tres ejercicios) × escenario (central, P10 o P90 con el desvío histórico de ±14,6 %).
- **Costo** = venta × (1 − margen del rubro); las palancas de precio por plazo y pedido mínimo suben el margen de las plazas.
- **Estructura** de cada entidad: dotación × costo por persona (13 sueldos) + gastos fijos y escalones (USD por año) + variables (% de la venta de la entidad o total).
- **Capital de trabajo**: días de cada mes calendario (promedio de tres ejercicios anclado al último cierre) × flujo de 12 meses. Respeta la estacionalidad de la campaña.
- **Caja y deuda**: la deuda bancaria se toma o se cancela para sostener la caja mínima; impuesto devengado al 35 % y pagado en noviembre.
- **EVA** = (EBIT + intereses cobrados a clientes) × (1 − 35 %) − WACC 18,29 % × capital operativo. Sin rentas de la macro.
- **Tope de estructura fija** de cada negocio = el menor entre lo que sostiene el central con EVA ≥ 0 y el P10 sin pérdida. Recorte máximo de un año: 25 % del fijo; lo demás es decisión estratégica.
- **Control**: margen = volumen + mezcla + margen; variable = volumen (presupuesto flexible) + gasto; fijo = gasto; sueldos = dotación + costo por persona; capital de trabajo = días + volumen.

## Instalación en el servidor de DESAB

```bash
cp env.example .env && nano .env      # host, usuario de SÓLO LECTURA, clave de la app
docker compose up -d --build          # http://servidor:8790
docker exec presupuesto-desab python servidor.py --actualizar   # primera foto de lo real
docker exec presupuesto-desab python servidor.py --preparar     # presupuesto base y optimizado del ejercicio en curso
```

En la PC de JPR: `iniciar.bat` (puerto 8790; «Actualizar» requiere VPN). El informe del entregable se regenera con `python informe.py <versión optimizada> <versión base>`.

## Archivos

| Archivo | Para qué |
|---|---|
| `extraer.py` | Consultas de sólo lectura a la base (ventas, resultados, saldos, deuda de clientes, vendedores, tipo de cambio) |
| `base.py` | Lo real por entidad y mes: estado de resultados, situación patrimonial (conciliada con el motor de la consultoría) y flujo |
| `motor.py` | El presupuesto: supuestos base, cálculo mensual integrado, EVA por entidad, Monte Carlo |
| `optimizar.py` | Valor de palancas, topes de estructura, plan óptimo, piso de precio y reglas |
| `control.py` | Presupuesto contra lo real y explicación de las variaciones |
| `servidor.py`, `index.html` | La app (Starlette + ECharts local) |
| `exportar.py`, `informe.py` | Excel y el informe del entregable |
| `config.py` | Entidades, cuentas, criterios de reparto, WACC, caja mínima, línea y límites |

## Supuestos a validar

- **Dotación**: la base no tiene legajos; se estimó desde los sueldos y cargas a 2.400 USD/mes por persona. RR.HH. carga la real.
- **Indemnizaciones** del ajuste: 10 sueldos por persona (validar con Legales).
- **Combustibles**: 16 días de cobro (medidos), stock 0,2 M y 15 días de proveedores (supuesto).
- **Mapa de cuentas**: el del ROIC por plaza, con los centros de distribución en Logística, el sueldo comercial con nombre de plaza en esa plaza y los rubros 2 (fertilizantes) y 3 (semillas) corregidos.
