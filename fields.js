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

// Jangan berinteraksi dengan verifikasi atau popup yang menutupi tombol.
const frame = Array.from(document.querySelectorAll('iframe')).find(el =>
    visible(el) && /captcha/i.test(el.title + ' ' + el.src) && el.clientHeight > 50);
if (frame) return {state: 'verify'};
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
