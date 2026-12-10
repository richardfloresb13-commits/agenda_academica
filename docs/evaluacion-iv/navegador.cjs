const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { performance } = require('node:perf_hooks');
const { chromium, request } = require('playwright');

const { url, credentials, due, wrongPassword, captureDirectory } = JSON.parse(fs.readFileSync(0, 'utf8'));
const captures = [];

async function capture(target, filename, options = {}) {
    if (!captureDirectory) return;
    await target.screenshot({
        path: path.join(captureDirectory, filename),
        animations: 'disabled',
        ...options,
    });
    captures.push(filename);
}

async function signIn(page) {
    await page.goto(url + '/login');
    await page.getByLabel('RUT', { exact: true }).fill(credentials.rut);
    const password = page.getByLabel('Contraseña', { exact: true });
    await password.fill(credentials.password);
    await password.press('Enter');
    await page.getByRole('heading', { name: 'Hoy', exact: true }).waitFor();
}

async function sharedActivity(page) {
    await signIn(page);
    await page.getByRole('button', { name: 'Nueva actividad' }).click();
    const editor = page.locator('#editor');
    const title = 'Actividad desde Chrome';
    await editor.getByLabel('Título').fill(title);
    await editor.getByLabel('Asignatura').selectOption('subject:demo-1-ramo');
    await editor.getByLabel('Tipo').selectOption('Trabajo');
    await editor.getByLabel('Prioridad').selectOption('Media');
    await editor.getByLabel('Fecha y hora de entrega (Santiago)', { exact: true }).fill(due);
    await editor.getByLabel('Activar aviso').uncheck();
    const [saved] = await Promise.all([
        page.waitForResponse(response => response.url() === url + '/api/change'
            && response.request().method() === 'POST'),
        editor.getByRole('button', { name: 'Guardar' }).click(),
    ]);
    assert.equal(saved.status(), 200);
    const { id } = await saved.json();
    const other = await request.newContext();
    try {
        const login = await other.post(url + '/api/login', {
            headers: { 'X-Agenda-Request': 'agenda', Origin: new URL(url).origin },
            data: credentials,
        });
        assert.equal(login.status(), 200);
        const agenda = await other.get(url + '/api/agenda');
        assert.equal(agenda.status(), 200);
        const savedTask = (await agenda.json()).activities.find(task => task.id === id);
        assert.deepEqual([savedTask.title, savedTask.subject, savedTask.due], [title, 'demo-1-ramo', due]);
        if (captureDirectory) {
            await page.getByRole('dialog').waitFor({ state: 'hidden' });
            await page.getByRole('button', { name: 'Actividades', exact: true }).click();
            await page.getByRole('heading', { name: 'Actividades', exact: true }).waitFor();
            await page.getByLabel('Buscar', { exact: true }).fill(title);
            await page.getByText(title, { exact: true }).waitFor();
            await capture(page.locator('main'), 'I01-actividad-guardada.png');
        }
        return `Chrome guardó «${title}» con HTTP 200. Una sesión HTTP independiente encontró el mismo registro, ramo demo-1-ramo y entrega ${due}.`;
    } finally {
        await other.dispose();
    }
}

async function keyboardLogin(page) {
    await page.goto(url + '/login');
    const rut = page.getByLabel('RUT', { exact: true });
    await rut.fill(credentials.rut);
    await rut.press('Tab');
    const field = page.getByLabel('Contraseña', { exact: true });
    assert.equal(await field.evaluate(el => el === document.activeElement), true);
    await field.fill(wrongPassword);
    await field.press('Enter');
    const alert = page.locator('#login [role=alert]');
    await alert.waitFor();
    const message = (await alert.textContent()).trim();
    assert.ok(message.length > 0);
    assert.equal(await page.locator('#login button[type=submit]').isEnabled(), true);
    await capture(page.locator('#login'), 'U01-error-ingreso.png', {
        mask: [rut, field],
        maskColor: '#667085',
    });
    await field.fill(credentials.password);
    await field.press('Enter');
    await page.getByRole('heading', { name: 'Hoy', exact: true }).waitFor();
    assert.equal(await page.locator('#perfil').textContent(), 'Estudiante');
    await capture(page, 'U01-ingreso-recuperado.png');
    return `Tab enfocó Contraseña. Enter mostró «${message}». Tras corregirla y pulsar Enter, apareció Hoy con el perfil Estudiante.`;
}

async function mobileCalendar(page) {
    await signIn(page);
    await page.getByRole('button', { name: 'Calendario', exact: true }).click();
    await page.getByRole('heading', { name: 'Calendario', exact: true }).waitFor();
    const saturdays = await page.locator('.calendar-day').evaluateAll(days => days
        .map(day => day.dataset.act.slice(4))
        .filter(date => new Date(date + 'T12:00:00').getDay() === 6).slice(0, 2));
    assert.equal(saturdays.length, 2);
    const [viewport, content] = await page.evaluate(() => [innerWidth, document.documentElement.scrollWidth]);
    assert.deepEqual([viewport, content], [360, 360]);
    for (const [index, date] of saturdays.entries()) {
        const cell = page.locator(`[data-act="day:${date}"]`);
        await cell.press('Enter');
        await page.locator(`[data-act="day:${date}"][aria-pressed=true]`).waitFor();
        await page.locator('.calendar-details .calendar-lessons').getByText('14:40–15:25').waitFor();
        await capture(page, `U02-calendario-sabado-${index + 1}.png`, { fullPage: true });
    }
    return `Enter seleccionó los días ${saturdays.join(' y ')}. Ambos mostraron la clase 14:40–15:25. La página midió 360 px de ancho dentro de una ventana de 360 px.`;
}

async function main() {
    const browser = await chromium.launch(process.env.AGENDA_CHROME
        ? { executablePath: process.env.AGENDA_CHROME }
        : { channel: 'chrome' });
    const cases = {};
    try {
        for (const [id, test, viewport] of [
            ['I01', sharedActivity, { width: 1366, height: 800 }],
            ['U01', keyboardLogin, { width: 1366, height: 800 }],
            ['U02', mobileCalendar, { width: 360, height: 740 }],
        ]) {
            const start = performance.now();
            const context = await browser.newContext({ viewport, locale: 'es-CL', timezoneId: 'America/Santiago' });
            const page = await context.newPage();
            page.setDefaultTimeout(8000);
            try {
                cases[id] = { estado: 'Satisfactoria', obtenido: await test(page) };
            } catch (error) {
                cases[id] = { estado: 'Fallida', obtenido: error.message };
            } finally {
                await context.close();
            }
            cases[id].segundos = Math.round(performance.now() - start) / 1000;
        }
        process.stdout.write(JSON.stringify({
            casos: cases, capturas: captures, navegador: browser.version(), node: process.version,
            playwright: require('playwright/package.json').version,
        }));
    } finally {
        await browser.close();
    }
}

main().catch(error => {
    console.error(error);
    process.exitCode = 1;
});
