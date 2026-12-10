const assert = require('node:assert/strict');
const fs = require('node:fs');
const { chromium } = require('playwright');

const { url, credentials, expected, screenshot } = JSON.parse(fs.readFileSync(0, 'utf8'));

async function main() {
    const browser = await chromium.launch({ channel: 'chrome' });
    try {
        const page = await browser.newPage({
            viewport: { width: 1366, height: 800 },
            locale: 'es-CL',
            timezoneId: 'America/Santiago',
        });
        await page.goto(url + '/login');
        await page.getByLabel('RUT', { exact: true }).fill(credentials.rut);
        const password = page.getByLabel('Contraseña', { exact: true });
        await password.fill(credentials.password);
        await password.press('Enter');
        await page.getByRole('heading', { name: 'Hoy', exact: true }).waitFor();
        assert.equal(await page.locator('#perfil').textContent(), 'Estudiante');
        await page.getByRole('button', { name: 'Actividades', exact: true }).click();
        await page.getByRole('heading', { name: 'Actividades', exact: true }).waitFor();
        await page.getByLabel('Buscar', { exact: true }).fill(expected.title);
        const matching = page.locator('#list .row').filter({ hasText: expected.title });
        await matching.waitFor();
        assert.equal(await matching.count(), 1);
        const text = await matching.innerText();
        assert.ok(text.includes(expected.subjectName));
        assert.ok(text.includes(expected.due.replace('T', ' ')));
        assert.ok(text.includes(expected.priority));

        const response = await page.request.get(url + '/api/agenda');
        assert.equal(response.status(), 200);
        const { activities } = await response.json();
        const rows = activities.filter(item => item.title === expected.title);
        assert.equal(rows.length, 1);
        const row = rows[0];
        for (const field of ['id', 'title', 'subject', 'due', 'type', 'priority', 'alarm_enabled']) {
            assert.equal(row[field], expected[field], field);
        }
        if (screenshot) await page.locator('main').screenshot({ path: screenshot, animations: 'disabled' });
        process.stdout.write(JSON.stringify({ status: response.status(), row, nombre_ramo: expected.subjectName,
            navegador: browser.version() }));
    } finally {
        await browser.close();
    }
}

main().catch(error => {
    console.error(error.message);
    process.exitCode = 1;
});
