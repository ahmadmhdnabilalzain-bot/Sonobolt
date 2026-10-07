# PANNs CNN6 and supporting AudioSet metadata

## Checkpoint: CC BY 4.0

**Work:** PANNs: Large-Scale Pretrained Audio Neural Networks for Audio Pattern
Recognition (Pretrained Models), Zenodo record 3987831, version v3.

**Creators:** Qiuqiang Kong, Yin Cao, Turab Iqbal, Yuxuan Wang, Wenwu Wang,
and Mark Plumbley. Affiliation information is retained in
`datacite-3987831.publisher.json`.

**Source:** https://zenodo.org/records/3987831

**Checkpoint:** `Cnn6_mAP=0.343.pth`, stored locally as `checkpoint.pth`.
No weight modification was performed in this rights review; the local bytes
match the publisher's checkpoint MD5. Renaming the file does not retrain it.

**Declared model-release license:** Creative Commons Attribution 4.0
International (CC BY 4.0).

**License:** https://creativecommons.org/licenses/by/4.0/

**Legal terms and warranty disclaimer:**
https://creativecommons.org/licenses/by/4.0/legalcode.en

The declaration is explicit in the publisher-deposited DOI registration,
https://api.datacite.org/dois/10.5281/zenodo.3987831, whose exact response is
retained in `datacite-3987831.publisher.json`. It is not inferred from the code
license. Retain attribution, source/license links and modification notices when
sharing the checkpoint; do not imply publisher endorsement or impose restrictions
on recipients' licensed rights.

## Model-definition code: MIT

Copyright (c) 2018-2020 Qiuqiang Kong.

Publisher repository: https://github.com/qiuqiangkong/audioset_tagging_cnn

The exact retained MIT text is `LICENSE.MIT`, corresponding to the repository
license at commit `d2f4b8c18eab44737fcc0de1248ae21eb43f6aa4`:
https://raw.githubusercontent.com/qiuqiangkong/audioset_tagging_cnn/d2f4b8c18eab44737fcc0de1248ae21eb43f6aa4/LICENSE.MIT

Retain the MIT copyright/permission notice for copied or adapted code. This
section does not relabel the checkpoint MIT.

## Supporting labels and ontology: separate Google terms

**AudioSet class index/labels:** Google Inc., AudioSet metadata, CC BY 4.0.
Original dataset/download description:
https://research.google.com/audioset/download.html

The local `labels.csv` is the unchanged 527-class index supplied through the
PANNs repository:
https://raw.githubusercontent.com/qiuqiangkong/audioset_tagging_cnn/master/metadata/class_labels_indices.csv
Retain Google attribution and https://creativecommons.org/licenses/by/4.0/.

**AudioSet ontology:** Google Inc.; Dan Ellis, v1, 2017-03-06, CC BY-SA 4.0.
Publisher description and license declaration:
https://github.com/audioset/ontology

The local `ontology.json` is unchanged in this review:
https://raw.githubusercontent.com/audioset/ontology/master/ontology.json

License and legal terms:
https://creativecommons.org/licenses/by-sa/4.0/
https://creativecommons.org/licenses/by-sa/4.0/legalcode.en

Retain attribution and modification notices. Distributing an adapted ontology
requires the applicable ShareAlike terms for that adaptation; the ontology's
license is not a declaration about the unrelated DJAI application source.

## Scope

Carry this notice, the retained DOI evidence and MIT text with any authorized
transfer of these exact assets. This review licenses no underlying YouTube
recordings, customer uploads or separate benchmark audio. Published aggregate
model scores do not establish local per-class accuracy or calibrated decisions.
