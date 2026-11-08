// npm test (from site-v3). What may reach PostHog after Accept (CODE-CHANGES B12).
import test from 'node:test';
import assert from 'node:assert/strict';
import { makeBeforeSend } from '../src/consent-filter.js';

const send = makeBeforeSend(['/', '/pricing/', '/questions/'], 'sonobolt.com');
const ev = (props) => ({ event: '$pageview', properties: props });

test('a bearer link in the referrer drops the event', () => {
  for (const ref of ['https://app.sonobolt.com/download/tok_abc123', 'https://app.sonobolt.com/m/tok_abc123', 'https://app.sonobolt.com/api/jobs/j1/mix.mp3?t=1']) {
    assert.equal(send(ev({ $current_url: 'https://sonobolt.com/pricing/', $referrer: ref }), '/pricing/'), null, ref);
  }
  assert.equal(send(ev({ $current_url: 'https://sonobolt.com/', $initial_referrer: 'https://app.sonobolt.com/jobs/j1' }), '/'), null);
  assert.equal(send(ev({ $prev_pageview_pathname: '/download/tok' }), '/'), null);
});

test('events from a page that is not the site, a 404 included, are dropped', () => {
  assert.equal(send(ev({ $current_url: 'https://sonobolt.com/download/tok' }), '/download/tok'), null);
  assert.equal(send(ev({}), '/anything-else/'), null);
});

test('every URL is cut to origin and path; emails and file names are scrubbed', () => {
  const out = send(ev({
    $current_url: 'https://sonobolt.com/questions/?utm=x#job=abc',
    $referrer: 'https://www.google.com/search?q=mix',
    $pathname: '/questions/?a=1',
    note: 'ahmad@example.com sent track01.wav from https://sonobolt.com/pricing/?x=1',
    $exception_list: [{ value: 'cannot read C:/music/track01.wav' }],
  }), '/questions/');
  assert.equal(out.properties.$current_url, 'https://sonobolt.com/questions/');
  assert.equal(out.properties.$referrer, 'https://www.google.com');
  assert.equal(out.properties.$pathname, '/questions/');
  assert.equal(out.properties.note, '[email] sent [file] from https://sonobolt.com/pricing/');
  assert.equal(out.properties.$exception_list[0].value, 'cannot read C:/music/[file]');
});

test('a bearer route in error text, encoded, with ; or without a leading slash drops the event', () => {
  for (const props of [
    { $exception_list: [{ value: 'GET /download/tok123 failed' }] },
    { $referrer: 'https://app.sonobolt.com/%64ownload/tok' },
    { $referrer: 'https://app.sonobolt.com/download;x=1/tok' },
    { x: '/jobs/j1?t=sec' },
    { $pathname: 'download/tok' },
  ]) assert.equal(send(ev(props), '/'), null, JSON.stringify(props));
});

test("someone else's URL keeps only its origin, and their paths never drop the event", () => {
  const out = send(ev({ $referrer: 'https://www.google.com/m/x', $initial_referrer: 'https://example.org/reset/SECRETTOKEN/confirm' }), '/');
  assert.equal(out.properties.$referrer, 'https://www.google.com');
  assert.equal(out.properties.$initial_referrer, 'https://example.org');
});
