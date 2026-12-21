// Versi cepat memakai fungsi step() yang sama dengan mode biasa.
// Cukup satu perjalanan Selenium untuk 50 baris. Setiap baris tetap diverifikasi.
const rows = arguments[0], resume = arguments[1], done = arguments[arguments.length - 1];
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));

async function run() {
    let sent = 0;
    let checks = 0;
    try {
        for (const row of rows) {
            let action = sent === 0 ? resume.action : 'fill';
            let clicked = sent === 0 && resume.clicked;
            const start = performance.now();
            while (true) {
                const status = step(row, action, clicked);
                if (status.state === 'sent') {
                    sent++;
                    await pause(6);
                    break;
                }
                if (status.state === 'practice') {
                    checks++;
                    clicked = true;
                    await pause(12);
                } else if (status.state === 'filled') {
                    action = 'submit';
                    await pause(8);
                } else if (status.state === 'mismatch') {
                    throw Error('Nilai form berbeda dari Excel');
                } else {
                    // Kembalikan kendali ke Python jika overlay menetap.
                    // Simpan fase agar baris yang sudah terisi tidak diulang.
                    if (performance.now() - start > 600) {
                        done({sent, checks, action, clicked, waiting: status.state});
                        return;
                    }
                    await pause(6);
                }
            }
        }
        done({sent, checks});
    } catch (error) {
        done({sent, checks, error: String(error)});
    }
}
run();
