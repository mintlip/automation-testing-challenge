// Dijalankan Selenium dengan satu baris Excel per panggilan.
// Cari ulang elemen setiap kali. Posisi, urutan, dan akhiran ID bisa berubah.
const record = arguments[0], mode = arguments[1];
const visible = el => el.getClientRects().length > 0 &&
    getComputedStyle(el).visibility !== 'hidden' && getComputedStyle(el).opacity !== '0';
const clean = text => (text || '').toLowerCase().replace(/[_:*-]+/g, ' ')
    .replace(/\s+/g, ' ').trim();
const buttons = Array.from(document.querySelectorAll('button, input[type=submit], [role=button]'))
    .filter(visible);
const nameOf = el => clean(el.innerText || el.value);
const submit = buttons.find(el => /^submit(?: \d+)?$/.test(nameOf(el)));
const start = buttons.find(el => nameOf(el) === 'start');
const login = buttons.some(el => /^(or login|or sign up|sign up|log in|login)$/.test(nameOf(el))) ||
    Array.from(document.querySelectorAll('input[type=password]')).some(visible);
if (login) return {state: 'login'};
if (!submit) return {state: start ? 'start' : 'wait'};

// Widget verifikasi eksternal harus diselesaikan di browser.
const frame = Array.from(document.querySelectorAll('iframe')).find(el =>
    visible(el) && /captcha|turnstile/i.test(el.title + ' ' + el.src) && el.clientHeight > 50);
if (frame) return {state: 'verify'};

// V2 menampilkan tombol latihan di dalam popup Bubble pada ronde acak.
// Cari panel dari tautan Privacy dan judulnya, tanpa masuk ke iframe.
function practicePanel() {
    if (location.origin !== 'https://www.theautomationchallenge.com' || location.pathname !== '/') return null;
    if (!buttons.some(el => /^round \d+ of 50$/.test(nameOf(el)))) return null;
    for (const link of document.querySelectorAll('a[href*="policies.google.com/privacy"]')) {
        if (!visible(link)) continue;
        for (let panel = link.parentElement; panel && panel !== document.body; panel = panel.parentElement) {
            if (panel.contains(submit)) break;
            if (clean(panel.innerText).includes('get through this recaptcha to continue') &&
                panel.querySelector('a[href*="policies.google.com/terms"]')) return panel;
        }
    }
    return null;
}
const panel = practicePanel();
if (panel) {
    if (panel.querySelector('iframe, .g-recaptcha, [data-sitekey], input[type=password]')) return {state:'verify'};
    if (arguments[2] === true || mode === 'check') return {state:'closing'};
    const candidates = [...panel.querySelectorAll('button,[role=button],input[type=checkbox],.bubble-element.clickable-element')]
        .filter(el => visible(el) && !el.closest('a') && !el.querySelector('a'));
    const targets = candidates.filter(el => !candidates.some(other => other !== el && el.contains(other)));
    if (targets.length !== 1) return {state:'covered'};
    const item = targets[0];
    if (item.disabled || item.checked || item.getAttribute('aria-checked') === 'true') return {state:'closing'};
    const r = item.getBoundingClientRect();
    const top = document.elementFromPoint(r.left + r.width/2, r.top + r.height/2);
    if (!top || !item.contains(top)) return {state:'covered'};
    item.click();
    return {state:'practice'};
}
if (submit.disabled || submit.getAttribute('aria-disabled') === 'true') return {state: 'wait'};
const rect = submit.getBoundingClientRect();
if (rect.top < 0 || rect.bottom > innerHeight || rect.right > innerWidth) {
    submit.scrollIntoView({block: 'center', inline: 'nearest'});
}
const box = submit.getBoundingClientRect();
const above = document.elementFromPoint(box.left + box.width/2, box.top + box.height/2);
if (above && !submit.contains(above)) return {state: 'covered'};

const aliases = {
    'annual savings': 'annual saving', 'annual automation saving': 'annual saving',
    'employer identification number': 'ein', 'date of first project': 'date',
    'company address': 'address'
};
function labelOf(input) {
    const names = [input.labels?.[0]?.innerText, input.getAttribute('aria-label'),
        input.parentElement?.innerText, input.parentElement?.parentElement?.innerText,
        input.placeholder, input.name, input.id.replace(/_input_field.*$/i, '')];
    for (const name of names) {
        const label = clean(name);
        const key = aliases[label] || label;
        if (Object.hasOwn(record, key)) return key;
    }
    return null;
}
const fields = {};
for (const input of document.querySelectorAll('input,textarea')) {
    if (!visible(input) || input.disabled || input.readOnly ||
        !['text','input','tel','search','textarea','url','email'].includes(input.type)) continue;
    const key = labelOf(input);
    if (!key) continue;
    if (fields[key]) return {state: 'ambiguous', key};
    fields[key] = input;
}
const keys = Object.keys(record);
const missing = keys.filter(k => !fields[k]);
if (missing.length) return {state: 'missing', missing};
const blank = keys.every(key => fields[key].value === '');
const matches = () => keys.every(key => fields[key].value === record[key]);

if (mode === 'fill') {
    // Tunggu formulir bersih setelah submit sebelumnya agar baris tidak lompat.
    if (!blank) return {state: 'waiting-reset'};
    for (const key of keys) {
        const input = fields[key];
        const proto = input.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
        input.focus({preventScroll:true});
        Object.getOwnPropertyDescriptor(proto, 'value').set.call(input, record[key]);
        input.dispatchEvent(new Event('input', {bubbles: true}));
        input.dispatchEvent(new Event('change', {bubbles: true}));
        input.blur();
    }
    return {state: matches() ? 'filled' : 'mismatch'};
}
if (mode === 'submit') {
    if (!matches()) return {state: 'mismatch'};
    submit.click();
    return {state: 'sent'};
}
return {state: blank ? 'ready' : 'busy'};
