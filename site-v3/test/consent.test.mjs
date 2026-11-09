// npm test (from site-v3). What may reach PostHog after Accept (CODE-CHANGES B12): an allowlist, closed by default.
import test from 'node:test';
import assert from 'node:assert/strict';
import { makeBeforeSend } from '../src/consent-filter.js';

const O = 'https://sonobolt.com';
const send = makeBeforeSend(['/', '/pricing/', '/questions/'], O);
const pv = (props, href = O + '/pricing/') => send({ uuid: 'u', event: '$pageview', timestamp: 't', properties: { token: 'phc_x', $current_url: href, ...props } }, href);

test('a token in $referrer drops the event', () => {
  for (const ref of [O + '/download/tok_abc', 'https://app.sonobolt.com/m/tok_abc', 'https://app.sonobolt.com/api/jobs/j1/mix.mp3?t=1', O + '/%64ownload/tok']) {
    assert.equal(pv({ $referrer: ref }), null, ref);
  }
});

test('free-text properties never leave: schemeless token, %2Fdownload%2F with a stray %, anything not allowed', () => {
  const out = pv({ note: 'see sonobolt.com/m/abc', x: '%2Fdownload%2Ftok%', $prev_pageview_pathname: '/download/tok', $set_once: { $initial_referrer: O + '/jobs/j1' } });
  assert.deepEqual(Object.keys(out.properties).sort(), ['$current_url', '$host', '$pathname', 'token']);
  assert.doesNotMatch(JSON.stringify(out), /abc|download|jobs|%/);
});

test('an allowed key with a value of the wrong type or shape is dropped', () => {
  const out = pv({
    $lib: 'web', $lib_version: '1.200.0', $browser: 'Chrome', $screen_width: 1440, $is_identified: false, distinct_id: '0192ab-cd',
    $os: 'see sonobolt.com/m/abc', $browser_language: 'en-GB; /download/tok', $session_id: 'a/b', $viewport_width: '1440',
    $timezone: 'Asia/Dubai', $time: 'now', token: 'phc_x/download',
  });
  assert.deepEqual(Object.keys(out.properties).sort(), ['$browser', '$current_url', '$host', '$is_identified', '$lib', '$lib_version', '$pathname', '$screen_width', '$timezone', 'distinct_id']);
});

test('autocapture and every other event are dropped', () => {
  for (const event of ['$autocapture', '$rageclick', '$dead_click', '$exception', '$snapshot', 'custom']) {
    assert.equal(send({ event, properties: { $current_url: O + '/', $elements_chain: 'a:text="ahmad@example.com"' } }, O + '/'), null, event);
  }
});

test('events from a page that is not one of the site pages are dropped', () => {
  assert.equal(pv({}, O + '/download/tok'), null);
  assert.equal(pv({}, O + '/m/abc'), null);
  assert.equal(pv({}, 'https://evil.example/pricing/'), null);
});

test("an allowed page keeps origin and path only; someone else's referrer keeps its origin", () => {
  const out = pv({ $referrer: 'https://www.google.com/search?q=mix', $browser: 'Chrome' }, O + '/questions/?email=a@b.co#job=1');
  assert.equal(out.properties.$current_url, O + '/questions/');
  assert.equal(out.properties.$pathname, '/questions/');
  assert.equal(out.properties.$referrer, 'https://www.google.com');
  assert.equal(out.properties.$referring_domain, 'www.google.com');
  assert.equal(out.properties.$browser, 'Chrome');
  assert.equal(pv({ $referrer: O + '/pricing/?x=1' }).properties.$referrer, O + '/pricing/');
});

test('$browser, $os, $device_type and $timezone are enumerations: known values pass, any other word is dropped', () => {
  const ok = pv({ $browser: 'Mobile Safari', $os: 'Mac OS X', $device_type: 'Tablet', $timezone: 'America/Argentina/Buenos_Aires' }).properties;
  assert.deepEqual([ok.$browser, ok.$os, ok.$device_type, ok.$timezone], ['Mobile Safari', 'Mac OS X', 'Tablet', 'America/Argentina/Buenos_Aires']);
  for (const l of ['en', 'en-GB', 'ar', 'ar-AE', 'fil']) assert.equal(pv({ $browser_language: l }).properties.$browser_language, l, l);
  for (const tz of ['UTC', 'Asia/Dubai', 'Etc/GMT+3', 'America/Port-au-Prince']) assert.equal(pv({ $timezone: tz }).properties.$timezone, tz, tz);
  const bad = {
    $browser: ['ahmad', 'Chrome 120', 'chrome', 'Chrome/../x', 'sonobolt.com', 'a'.repeat(41), '', 7],
    $os: ['ahmad', 'Windows 11 Pro', 'windows', 'Ubuntu 24.04', 'x'],
    $device_type: ['ahmad', 'Phone 12', 'desktop', 'iPhone'],
    $browser_language: ['ahmad', 'EN', 'en-gb', 'en-GB-x-tok', 'en-GBR', 'en_GB', 'e', 'abcd', 'zh-Hans-CN', 'en-GB; x'],
    $timezone: ['Etc/SECRETTOKENabcdefghijklmn123/zzzzzzzzzzzzzzzzzzzzzzzzzzzzzz', 'Asia/SECRETTOKEN', 'Europe/Zzzzz', 'America/Argentina/Buenos_Aires/' + 'x'.repeat(30), 'ahmad', 'Dubai', 'Asia', 'Asia/', '/Asia/Dubai', 'Mars/Olympus', 'asia/dubai', 'Asia/Dubai/A/B', 'Asia/Dubai;x', 'Asia/Du bai', 'UTC/'],
  };
  for (const [k, values] of Object.entries(bad)) {
    for (const v of values) assert.ok(!(k in pv({ [k]: v }).properties), `${k}=${v}`);
  }
});
