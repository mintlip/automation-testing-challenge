// Versi cepat memakai fungsi step() yang sama dengan mode biasa.
// Cukup satu perjalanan Selenium untuk 50 baris. Setiap baris tetap diverifikasi.
const rows = arguments[0], done = arguments[arguments.length - 1];
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));

async function run() {
    let sent = 0;
    try {
        for (const row of rows) {
            let action = 'fill';
            let deadline = performance.now() + 35000;
            let paused = false;
            while (true) {
                const status = step(row, action);
                if (status.state === 'sent') {
                    sent++;
                    await pause(6);
                    break;
                }
                if (status.state === 'filled') {
                    action = 'submit';
                    await pause(8);
                } else if (status.state === 'mismatch') {
                    throw Error('Nilai form berbeda dari Excel');
                } else if (['verify', 'covered', 'login'].includes(status.state)) {
                    if (!paused) deadline = performance.now() + 180000;
                    paused = true;
                    await pause(100);
                } else {
                    await pause(6);
                }
                if (performance.now() > deadline) throw Error(JSON.stringify(status));
            }
        }
        done({sent});
    } catch (error) {
        done({sent, error: String(error)});
    }
}
run();
