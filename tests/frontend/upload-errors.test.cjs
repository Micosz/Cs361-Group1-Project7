'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '../..');
const authClientSrc = fs.readFileSync(path.join(ROOT, 'public/assets/auth-client.js'), 'utf8');

function loadAuthClient(fetchImpl) {
    const window = { CSTU_AUTH_CONFIG: { enabled: true }, dispatchEvent: () => {} };
    const context = vm.createContext({
        window,
        fetch: fetchImpl,
        AbortController,
        setTimeout,
        clearTimeout,
        FormData,
        Event: class Event { constructor(type) { this.type = type; } },
        console,
    });
    vm.runInContext(authClientSrc, context);
    return window.CstuAuth;
}

test('auth-client converts request timeout into a readable Thai error', async () => {
    const client = loadAuthClient((url, options) => {
        assert.equal(options.cache, 'no-store');
        assert.equal(options.credentials, 'same-origin');
        return new Promise((resolve, reject) => {
            options.signal.addEventListener('abort', () => {
                const err = new Error('signal is aborted without reason');
                err.name = 'AbortError';
                reject(err);
            });
        });
    });
    await assert.rejects(
        () => client.request('/proposals/test/files/draft', { method: 'POST', timeoutMs: 20 }),
        error => {
            assert.equal(error.code, 'REQUEST_TIMEOUT');
            assert.equal(error.name, 'TimeoutError');
            assert.match(error.message, /หมดเวลา/);
            assert.doesNotMatch(error.message, /signal is aborted/);
            return true;
        }
    );
});

test('auth-client turns non-JSON 403 (e.g. WAF block) into a security-block message', async () => {
    const client = loadAuthClient(async () => ({
        ok: false,
        status: 403,
        headers: { get: name => name.toLowerCase() === 'content-type' ? 'text/html; charset=utf-8' : null },
        text: async () => '<html>403 Forbidden</html>',
    }));
    await assert.rejects(
        () => client.request('/proposals/test/files/draft', { method: 'POST' }),
        error => {
            assert.equal(error.status, 403);
            assert.equal(error.contentType, 'text/html');
            assert.match(error.message, /ระบบความปลอดภัยปฏิเสธ/);
            return true;
        }
    );
});
