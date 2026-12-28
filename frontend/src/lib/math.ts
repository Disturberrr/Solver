import { liteAdaptor } from 'mathjax-full/js/adaptors/liteAdaptor.js';
import { RegisterHTMLHandler } from 'mathjax-full/js/handlers/html.js';
import 'mathjax-full/js/input/tex/ams/AmsConfiguration.js';
import { TeX } from 'mathjax-full/js/input/tex.js';
import { mathjax } from 'mathjax-full/js/mathjax.js';
import { SVG } from 'mathjax-full/js/output/svg.js';

export interface MathSvg { xml: string; /** размеры в em */ width: number; height: number; depth: number }

const adaptor = liteAdaptor();
RegisterHTMLHandler(adaptor);
const doc = mathjax.document('', { InputJax: new TeX({ packages: ['base', 'ams'] }), OutputJax: new SVG({ fontCache: 'none' }) });
const cache = new Map<string, MathSvg | null>();

/** LaTeX → SVG прямо на устройстве: формулы видны офлайн и без WebView. null — если запись некорректна. */
export function renderMath(latex: string, display: boolean): MathSvg | null {
  const key = (display ? 'd' : 'i') + latex;
  const hit = cache.get(key);
  if (hit !== undefined) return hit;
  let out: MathSvg | null = null;
  try {
    const xml: string = adaptor.innerHTML(doc.convert(latex, { display }));
    const box = /viewBox="([-\d.]+) ([-\d.]+) ([-\d.]+) ([-\d.]+)"/.exec(xml);
    if (box && !xml.includes('data-mjx-error')) {
      const [, , y, w, h] = box.map(Number);
      out = { xml: clean(xml), width: w / 1000, height: h / 1000, depth: (h + y) / 1000 };
    }
  } catch {
    out = null;
  }
  if (cache.size > 600) cache.delete(cache.keys().next().value!);
  cache.set(key, out);
  return out;
}

function clean(xml: string): string {
  let first = true;
  return xml
    // вложенные <svg> (части больших скобок) на телефоне не позиционируются — заменяем их группами
    .replace(/<svg([^>]*)>/g, (tag, attrs: string) => {
      if (first) { first = false; return tag; }
      const n = (k: string) => Number(new RegExp(`\\s${k}="([-\\d.]+)`).exec(attrs)?.[1] ?? 0);
      const vb = /viewBox="([-\d.]+) ([-\d.]+)/.exec(attrs);
      return `<g transform="translate(${n('x') - Number(vb?.[1] ?? 0)},${n('y') - Number(vb?.[2] ?? 0)})">`;
    })
    .replace(/<\/svg>(?=[\s\S]*<\/svg>)/g, '</g>')
    .replace(/ (?:data-[\w-]+|role|focusable|style)="[^"]*"/g, '')
    .replace(/font-family="serif"/g, 'font-family="Onest_400Regular"')
    .replace(/font-size="884px"/g, 'font-size="820"');
}
