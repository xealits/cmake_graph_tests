const svg = document.currentScript.closest('svg');
const HL_SOURCE = 'hl_source', HL_TARGET = 'hl_target';
const HL_SOURCE_CLICK = 'hl_source_click', HL_TARGET_CLICK = 'hl_target_click';
const HL_ORIGIN_CLICK = "hl_origin_click";
const nodes = [...svg.querySelectorAll('g.node')];
const els = [...svg.querySelectorAll('g.node,g.edge')];
//const els = [...svg.querySelectorAll('[class], [id]')];
const clickedIds = new Set();

const setClicked = () => els.forEach(e => {
    const matches_source = [...clickedIds].some(
        id => e.classList.contains(id + '_source')
    );
    const matches_target = [...clickedIds].some(
        id => e.classList.contains(id + '_target')
    );
    e.classList.toggle(HL_SOURCE_CLICK, matches_source);
    e.classList.toggle(HL_TARGET_CLICK, matches_target);
});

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

for (const el of nodes) {
    el.addEventListener('click', () => {
    if (!el.id) return;
    el.classList.toggle(HL_ORIGIN_CLICK);
    if (clickedIds.has(el.id)) {
        clickedIds.delete(el.id);
    } else {
        clickedIds.add(el.id);
    }
    setClicked();
    });
}