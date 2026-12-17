const svg = document.currentScript.closest('svg');
const HL_SOURCE = 'hl_source', HL_TARGET = 'hl_target';
const nodes = [...svg.querySelectorAll('g.node')];
const els = [...svg.querySelectorAll('g.node,g.edge')];
//const els = [...svg.querySelectorAll('[class], [id]')];

const clear = () => els.forEach(e =>
    e.classList.remove(HL_SOURCE, HL_TARGET));

for (const el of nodes) {
    el.addEventListener('mouseenter', () => {
    if (!el.id) return;
    clear();
    for (const e of els) {
        if (e.classList.contains(el.id + '_source')) e.classList.add(HL_SOURCE);
        if (e.classList.contains(el.id + '_target')) e.classList.add(HL_TARGET);
    }
    });
    el.addEventListener('mouseleave', clear);
}