// #266: role-based end-to-end journey and outage recovery for the #265 agreement report.
// Expected totals come from docs/evidence/v7-expected-results.md (term 2026-11-01 – 2027-03-31).
const { test, expect } = require('@playwright/test');
const fs = require('node:fs/promises');
const path = require('node:path');
const { startFixture } = require('./fixture.cjs');

const mou = 'MoU ฉบับที่ 1 — ความร่วมมือทางวิชาการและกิจกรรม AI';
const moa = 'MoA ฉบับที่ 2 — โครงการแลกเปลี่ยนวิจัยนักศึกษา';
const topic = 'ส่งกำหนดการอบรมให้ผู้เข้าร่วมล่วงหน้า';
const evidence = process.env.CSTU_V7_REPORT_EVIDENCE_DIR;
const overview = '/work.html?view=overview#board-section';
const exportButton = page => page.getByRole('button', { name: 'ส่งออกรายงาน CSV' });
const report = page => page.locator('.overview-agreement-report');
// Columns: ข้อตกลง | กิจกรรม | นักศึกษายืนยันสิทธิ์ | ผ่านแต่ยังไม่ยืนยัน | ความคิดเห็น | แบบฟอร์ม (ชุด · คำตอบ)
const reportRow = (page, id) => report(page).locator(`tr[data-agreement-id="${id}"] > *`);

async function screenshot(page, anchor, filename) {
    if (!evidence) return;
    await fs.mkdir(evidence, { recursive: true });
    await anchor.evaluate(el => window.scrollTo({ top: window.scrollY + el.getBoundingClientRect().top - 95, behavior: 'instant' }));
    await page.evaluate(() => document.fonts.ready);
    await page.screenshot({ path: path.join(evidence, filename), animations: 'disabled' });
}

async function csv(page, filename) {
    const pending = page.waitForEvent('download');
    await exportButton(page).click();
    const download = await pending;
    const contents = await fs.readFile(await download.path(), 'utf8');
    // Aggregate report only: no student names/IDs, respondent names or skipped e-mail column.
    expect(contents).not.toMatch(/@example\.invalid|ชื่อผู้(ตอบ|สมัคร)จำลองสำหรับตรวจการแสดงผล|student-(a|b|pending)/);
    if (evidence && filename) await download.saveAs(path.join(evidence, filename));
    return contents;
}

async function apply(page, agreementId, status = '') {
    const form = page.locator('.overview-filters');
    if (agreementId) await expect(form.locator(`[name=agreementId] option[value="${agreementId}"]`)).toBeAttached();
    await form.locator('[name=agreementId]').selectOption(agreementId);
    await form.locator('[name=status]').selectOption(status);
    const ready = page.waitForResponse(r => new URL(r.url()).pathname === '/api/overview');
    await form.getByRole('button', { name: 'แสดงผล' }).click();
    await ready;
    await expect(exportButton(page)).toBeEnabled();
}

test('Staff follows a partner to the MoA Exchange, imports Feedback, and the term report matches its CSV', async ({browser}) => {
    const fx = await startFixture();
    try {
        await fx.send('seed_term');
        await fx.send('login', {client: 'office', user: 'staff'});
        const page = await fx.browserPage(browser, 'office');
        await page.goto('/work.html?kind=partners&id=partner-v7-demo#board-section');
        await page.locator('#detailModal .partner-agreements').getByRole('button', { name: moa, exact: true }).click();
        const dialog = page.locator('#record-detail[open]');
        await dialog.locator('.agreement-work').getByRole('button', { name: 'โครงการแลกเปลี่ยนวิจัยภาคฤดูร้อน' }).click();
        await dialog.getByRole('tab', { name: 'ผลตอบรับจากแบบฟอร์ม' }).click();
        await dialog.getByRole('button', { name: 'นำเข้าแบบฟอร์ม' }).click();
        const editor = dialog.locator('form.form-import-editor');
        await editor.locator('[type=file]').setInputFiles({
            name: 'ผลตอบรับเทอมตัวอย่าง.csv', mimeType: 'text/csv',
            buffer: Buffer.from('ประเด็นติดตาม,ข้อเสนอแนะ\nเตรียมภาษา,เพิ่มชั่วโมงฝึก\nที่พัก,ส่งแผนที่ล่วงหน้า\nการเดินทาง,แจ้งเวลานัดหมาย')
        });
        await expect(editor.getByLabel('ชีต')).toBeEnabled();
        await editor.getByLabel('ชื่อแบบฟอร์ม').fill('แบบติดตามหลังแลกเปลี่ยน');
        await editor.getByLabel('คำตอบจาก').selectOption('participant');
        await editor.getByRole('button', { name: 'ดูตัวอย่าง' }).click();
        await editor.getByRole('button', { name: 'ยืนยันนำเข้า 3 คำตอบ' }).click();
        await expect(dialog.locator('.form-batch')).toContainText('แบบติดตามหลังแลกเปลี่ยน');
        await dialog.locator('#detail-close').click();

        await page.goto(overview);
        const form = page.locator('.overview-filters');
        await expect(exportButton(page)).toBeEnabled();
        await form.locator('[name=startDate]').fill('2026-11-01');
        await form.locator('[name=endDate]').fill('2027-03-31');
        // Filters changed but not applied: CSV would not match the screen, so export pauses.
        await expect(exportButton(page)).toBeDisabled();

        // V7-MOU1 in term: 2 activities (A3 in June is outside), 0 confirmed students, 1 comment with a follow-up topic.
        await apply(page, 'mou-v7-1');
        await expect(report(page).locator('tbody tr')).toHaveCount(1);
        await expect(reportRow(page, 'mou-v7-1')).toHaveText([`MoU · ${mou}`, '2', '0', '0', '1', '0 · 0']);
        await expect(report(page)).toContainText(topic);
        await screenshot(page, report(page), 'mou-term.png');
        const first = await csv(page, 'mou-term.csv');
        expect(first).toContain(`"ข้อตกลง: MoU ${mou}","กิจกรรม","2"`);
        expect(first).toContain(`"ข้อตกลง: MoU ${mou}","นักศึกษายืนยันสิทธิ์ Exchange","0"`);
        expect(first).toContain(`"ข้อตกลง: MoU ${mou}","Feedback ความคิดเห็น","1"`);
        expect(first).toContain(topic);
        expect(first).not.toContain(moa);

        // V7-MOA2 + Exchange status "ongoing": 2 confirmed (S1, S2), 1 passed but not confirmed (S3), 1 form batch · 3 answers.
        await apply(page, 'moa-v7-2', 'ongoing');
        await expect(reportRow(page, 'moa-v7-2')).toHaveText([`MoA · ${moa}`, '0', '2', '1', '0', '1 · 3']);
        await expect(report(page).locator('.overview-panel-total')).toHaveText('นักศึกษายืนยันสิทธิ์ 2 คน');
        await expect(report(page)).not.toContainText(mou);
        const forms = page.locator('.overview-form-feedback');
        await expect(forms.locator('.overview-panel-total')).toHaveText('รวม 1 ชุด · 3 คำตอบ');
        await screenshot(page, report(page), 'moa-term.png');
        const second = await csv(page, 'moa-term.csv');
        expect(second).toContain('"ภาพรวม","นักศึกษายืนยันสิทธิ์ Exchange","2"');
        expect(second).toContain('"ภาพรวม","ผ่านแต่ยังไม่ยืนยันสิทธิ์ (ไม่นับรวม)","1"');
        expect(second).toContain(`"ข้อตกลง: MoA ${moa}","Feedback คำตอบจากแบบฟอร์ม","3"`);
        expect(second).toContain(`"ตัวกรอง","ข้อตกลง","${moa}"`);
        expect(second).not.toContain(mou);
        await forms.getByRole('button', {name: 'ดูแหล่งที่มาและคำตอบ'}).click();
        await expect(forms.locator('.overview-source-detail')).toContainText('ส่งแผนที่ล่วงหน้า');
        await expect(page.locator('.overview-dashboard')).not.toContainText('ชื่อผู้สมัครจำลองสำหรับตรวจการแสดงผล');

        // No completed Exchange under the MoA: nothing counted.
        await apply(page, 'moa-v7-2', 'completed');
        await expect(report(page).locator('.overview-panel-total')).toHaveText('นักศึกษายืนยันสิทธิ์ 0 คน');
        await expect(forms.locator('.overview-panel-total')).toHaveText('รวม 0 ชุด · 0 คำตอบ');

        // All agreements in term: partner-only Feedback stays in "ยังไม่ระบุข้อตกลง" and is not added to any agreement.
        await apply(page, '');
        await expect(report(page).locator('tr[data-agreement-status="unspecified"] > *').nth(4)).toHaveText('1');
        await expect(reportRow(page, 'mou-v7-1').nth(4)).toHaveText('1');

        // Without the term filter the June activity returns: MoU has 3 activities.
        await form.locator('[name=startDate]').fill('');
        await form.locator('[name=endDate]').fill('');
        await apply(page, 'mou-v7-1');
        await expect(reportRow(page, 'mou-v7-1').nth(1)).toHaveText('3');
    } finally { await fx.close(); }
});

test('Executive recovers from an unavailable report; Coordinator sees only assigned work and no Overview', async ({browser}) => {
    const fx = await startFixture();
    try {
        await fx.send('seed_term');
        await fx.send('login', {client: 'manager', user: 'executive'});
        await fx.send('login', {client: 'owner', user: 'coordinator'});
        const page = await fx.browserPage(browser, 'manager');
        await page.goto(overview);
        await expect(exportButton(page)).toBeEnabled();
        // Simulate the API being unavailable once (HTTP 503).
        await page.route('**/api/overview*', route => route.fulfill({status: 503, json: {error: 'unavailable'}}), {times: 1});
        await page.getByRole('button', { name: 'แสดงผล' }).click();
        await expect(page.locator('.overview-status')).toHaveAttribute('data-state', 'error');
        await expect(page.locator('.overview-tab-content')).toContainText('โหลดข้อมูลสรุปไม่สำเร็จ กรุณาลองใหม่');
        await expect(page.locator('.overview-agreement-report')).toHaveCount(0);
        await expect(exportButton(page)).toBeDisabled();
        await screenshot(page, page.locator('.overview-filters'), 'outage.png');
        // Recovery: pressing "แสดงผล" again on the same page restores the report and export.
        await page.getByRole('button', { name: 'แสดงผล' }).click();
        await expect(page.locator('.overview-status')).toHaveAttribute('data-state', 'ready');
        await expect(exportButton(page)).toBeEnabled();
        await expect(reportRow(page, 'moa-v7-2').nth(2)).toHaveText('2');
        expect(await csv(page, 'executive-recovered.csv')).toContain('"ภาพรวม","นักศึกษายืนยันสิทธิ์ Exchange","2"');

        const owner = await fx.browserPage(browser, 'owner');
        await owner.goto('/work.html?kind=partners&id=partner-v7-demo#board-section');
        const links = owner.locator('#detailModal .partner-agreements');
        await expect(links.getByRole('button', {name: mou, exact: true})).toBeVisible();
        await expect(links.getByRole('button', {name: moa, exact: true})).toHaveCount(0);
        await links.getByRole('button', {name: mou, exact: true}).click();
        await expect(owner.locator('.agreement-links-activities button')).toHaveCount(3);
        await screenshot(owner, owner.locator('.agreement-work'), 'coordinator.png');
        await owner.goto(overview);
        await expect(owner.locator('#board-overview')).toBeHidden();
        await expect(exportButton(owner)).toHaveCount(0);
        // The API itself refuses the report for a Coordinator (not only the hidden button).
        const denied = await owner.evaluate(async () => (await fetch('/api/overview', {credentials: 'include'})).status);
        expect(denied).toBe(403);
    } finally { await fx.close(); }
});
