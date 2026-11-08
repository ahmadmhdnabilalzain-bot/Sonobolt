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

test('autocapture and every other event are dropped', () => {
  for (const event of ['$autocapture', '$rageclick', '$dead_click', '$exception', 'custom']) {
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
