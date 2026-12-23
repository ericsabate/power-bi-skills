# Skills de Power BI para agentes de IA

Cinco skills gratis para Claude Code y GitHub Copilot. Lo pides con tus palabras y el agente revisa o cambia los archivos de tu informe.

[English version](README.md) · [Míralas en la web](https://ericsabate.com/es/skills-power-bi.html)

![El mismo informe de Power BI antes y después de añadir un menú](img/before-after-es.jpg)

| Skill | Tú dices | Qué hace |
| --- | --- | --- |
| [report-check](report-check) | "Revisa este informe antes de que lo envíe. Empieza por lo que está roto." | Lista lo que está roto, lo que es un riesgo y lo que cuesta leer, con una nota sobre 100. Solo lee. |
| [power-bi-navigation](power-bi-navigation) | "Añade un menú lateral a este informe, con un panel de filtros por región y mes." | Pone uno de cinco menús en todas las páginas: grupos, árbol, iconos, pestañas o dock. También lo quita y deja los archivos como estaban. |
| [ai-ready-model](ai-ready-model) | "¿Este modelo está listo para Copilot? Arregla lo que sea seguro y redacta las descripciones que faltan." | Puntúa el modelo semántico, oculta claves, evita sumas por error y lista lo que necesita descripción. |
| [power-bi-date-table](power-bi-date-table) | "Añade una tabla calendario con festivos de España y compara las ventas con el año anterior." | Añade una tabla calendario (festivos de diez países, días laborables, año fiscal) unida a tus datos, y el acumulado, el año anterior, el crecimiento o los últimos 12 meses de tus medidas. |
| [pbip-translate](pbip-translate) | "Haz una versión en español de este informe. Enséñame los textos antes de aplicarlos." | Reúne todos los textos en una lista y crea un segundo proyecto en el otro idioma. Tablas y medidas conservan su nombre. |

## Instalación

**Claude Code**, en dos líneas:

```
/plugin marketplace add ericsabate/power-bi-skills
/plugin install power-bi-skills@ericsabate
```

O copia la carpeta de la skill en `~/.claude/skills/`, o en `.claude/skills/` dentro de tu proyecto.

**GitHub Copilot en VS Code:** cópiala en `.github/skills/` de tu proyecto, o en `~/.copilot/skills/`.

Necesitas Python 3.9 o posterior, Node 18 o posterior para la tabla calendario, y un informe guardado como proyecto de Power BI (Archivo > Guardar como > PBIP). Ciérralo en Power BI Desktop y guarda una copia antes de empezar.

## Qué se ha probado

- Las otras cuatro en Power BI Desktop 2.151 en Windows, con los archivos validados con los esquemas públicos de Microsoft.
- Poner y quitar cada uno de los cinco menús devolvió exactamente los mismos archivos.
- report-check dio 52 sobre 100 a un primer borrador recargado y 100 a su versión rehecha. La nota es una vara de medir de la skill, no una métrica de Microsoft, y no sabe si tus cifras son correctas.
- Los botones se comprobaron en los archivos y en Desktop, no en el servicio de Power BI.

- power-bi-date-table se comparó con Power BI Desktop 2.161: 14 tablas calendario de 2.922 días y 80.580 valores de medidas de tiempo, todos iguales a los del programa.

## Lo mismo sin agente

Estas páginas gratis funcionan en el navegador: [tabla calendario](https://ericsabate.com/es/tabla-calendario-power-bi.html), [medidas de tiempo](https://ericsabate.com/es/medidas-inteligencia-tiempo-power-bi.html), [medidas SVG](https://ericsabate.com/es/medidas-svg-power-bi.html) y [temas](https://ericsabate.com/es/generador-temas-power-bi.html).

## ¿Quieres el informe entero montado?

Report Studio es la de pago. Monta las páginas sobre tu propio modelo: menú, filtros, tarjetas, gráficos, tooltips y una guía. [Mira un informe antes y después](https://ericsabate.com/es/skills-power-bi.html).

## Ideas y problemas

[Abre un issue](../../issues) o escríbeme por [LinkedIn](https://www.linkedin.com/in/ericsabate/).

Hecho por Eric Sabaté Muga. Licencia MIT. Power BI es una marca de Microsoft. Este es un proyecto independiente.
