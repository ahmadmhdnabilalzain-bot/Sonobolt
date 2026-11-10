# Photographs on the site

Every photograph here is used under a licence that allows free commercial use without attribution. We credit them anyway. Each was graded into the brand (mostly monochrome, deep blacks, faint cobalt and copper) by `site-v3/tools/photos.py` and is otherwise unretouched: a photo that would need a sign, logo or face hidden is replaced, not patched (DJAI-288). None shows a recognisable face or a brand. The crowd photo was replaced on 10 November 2026 (the first one needed a stage sign blurred).

| File | Photo | By | Licence |
|---|---|---|---|
| `decks-*` | [A hand on a DJ deck in a dark booth, a record spinning beside it](https://unsplash.com/photos/a-dj-mixing-music-on-a-turntable-in-a-dark-room-8csKVPUIc7g) | [Nereid Ndreu](https://unsplash.com/@nereiq) | [Unsplash License](https://unsplash.com/license) |
| `crowd-*` | [A crowd seen from behind, facing a stage in blue light](https://unsplash.com/photos/silhouetted-crowd-watches-a-concert-under-bright-blue-stage-lights-VBxbJyOVsO4) | [Patrick von der Wehd](https://unsplash.com/@patrick_von_der_wehd) | [Unsplash License](https://unsplash.com/license) |
| `speakers-*` | [A wall of speakers lit from behind](https://unsplash.com/photos/wall-of-speakers-with-blue-lighting-BTxrgAoebTw) | [Zach M](https://unsplash.com/@zachmmalin) | [Unsplash License](https://unsplash.com/license) |
| `console-*` | [Rows of faders on a studio mixing console](https://unsplash.com/photos/black-and-white-sound-mixing-console-with-illuminated-faders-ssuTPiPkcWY) | [Denny Müller](https://unsplash.com/@redaquamedia) | [Unsplash License](https://unsplash.com/license) |
| `vinyl-*` | [Light catching the grooves of a record](https://unsplash.com/photos/vinyl-record-grooves-in-warm-light-7mIpAy4Wjt4) | [Barney Goodman](https://unsplash.com/@bgoodpic) | [Unsplash License](https://unsplash.com/license) |

The Unsplash License asks for no notice; it does not allow selling the photos unaltered or using them to build a competing photo service, neither of which this site does. Retrieved 10 November 2026. The press photographs of DJ Zaino (`../press/`) are his own and are not covered here.

How they were fetched: the session's network could not reach the image host directly, so each was taken from a 2560 px render of its Unsplash page (about 2440 px wide). To replace them with the full-size originals, download each `image` address in `photos.json`, name it by its `file`, and run `python3 tools/photos.py <folder>`.
