# CNN6 transfer-rights evidence

Reviewed 7 October 2026. **The exact locally retained CNN6 checkpoint has an
explicit CC BY 4.0 pretrained-model release declaration.** Its transfer-rights
record is closed for an authorized copy accompanied by the retained notices.
No model transfer, inference, new model download or production mutation occurred
in this review.

## Primary evidence chain

1. The [publisher Zenodo release](https://zenodo.org/records/3987831) is titled
   *PANNs: Large-Scale Pretrained Audio Neural Networks for Audio Pattern
   Recognition (Pretrained Models)*, version v3. Its file list explicitly
   includes `Cnn6_mAP=0.343.pth`, approximately 23.7 MB, with publisher MD5
   `e25e26b84585b14c7754c91e48efc9be`.
2. The [publisher repository](https://github.com/qiuqiangkong/audioset_tagging_cnn)
   directly links that pretrained-model release. Its repository code has an
   [MIT license](https://raw.githubusercontent.com/qiuqiangkong/audioset_tagging_cnn/d2f4b8c18eab44737fcc0de1248ae21eb43f6aa4/LICENSE.MIT).
   Code terms alone were not used to infer weight terms.
3. The [DOI registrar's publisher-deposited record](https://api.datacite.org/dois/10.5281/zenodo.3987831)
   independently names the same pretrained-model release and Zenodo record.
   Its `data.attributes.rightsList` explicitly declares
   `rightsIdentifier: cc-by-4.0`, with
   `rightsUri: https://creativecommons.org/licenses/by/4.0/legalcode`.
   The exact successful JSON response is retained at
   `third_party/panns-cnn6/datacite-3987831.publisher.json`; it was read with a
   512 KiB cap and parsed before storage. The record reports update time
   `2020-08-17T09:42:24Z`.

Zenodo's HTML text extraction exposed a blank License field. Its direct API
returned HTTP 403; failed content was removed and was not retained as publisher
JSON. The successful DataCite declaration closes the license evidence gap
without treating secondary project notices or the old CNN14 local license claim
as authority. No denied API request was repeated.

## Exact local identities verified by file hashing

The acquisition manifest was preserved, not rewritten.

| Local asset | Bytes | SHA-256 |
| --- | ---: | --- |
| `models/panns-cnn6/manifest.json` | 1190 | `d0ece72e340637beb817d2aa52d24fec4ed536e9ae50043f635b9c2303ab9b67` |
| `models/panns-cnn6/checkpoint.pth` | 23698321 | `8a17541944f2623a2a0164e072ac2f915dcedca99968083cc44bfbc7eb682275` |
| `models/panns-cnn6/labels.csv` | 14675 | `cdd1049833c4b86127c2773ac0d14a2754b6a6d0d1798002ed5c66e699708429` |
| `models/panns-cnn6/ontology.json` | 342780 | `9c685f4403eecc3ca9be37fd7285cf212feaaea6ff7229d3e7ca89e0d1f2d15d` |
| `third_party/panns-cnn6/LICENSE.MIT` | 1102 | `5f8aeb556222b903f917a26307f54fcb9a2be6454c904b80b53e905c6063b4ce` |
| `third_party/panns-cnn6/datacite-3987831.publisher.json` | 7802 | `6b5f6e0777c322d75d60a868f2110a8ef69a365576dd518bc34e851e78a2135e` |

The checkpoint's independently computed local MD5 is
`e25e26b84585b14c7754c91e48efc9be`, matching the current publisher file list and
the retained manifest. The SHA-256 matches the acquisition manifest. The three
asset byte sizes and SHA-256 values match that manifest. No checkpoint contents
were deserialized or executed.

## Notices required for the authorized evaluation copy

Carry `third_party/panns-cnn6/NOTICE.md`, `LICENSE.MIT` and the retained DOI JSON
with the selected unchanged asset files. The notice identifies all six creators,
the model-release title/source/license, the absence of weight changes, the
publisher code copyright/license and the separate metadata terms.

The [CC BY 4.0 terms](https://creativecommons.org/licenses/by/4.0/legalcode.en)
permit copying/sharing subject to attribution, license information, applicable
modification notices and preservation of recipients' licensed rights. The
notice includes the license and warranty-disclaimer links and no endorsement.

The [Google AudioSet download page](https://research.google.com/audioset/download.html)
declares CC BY 4.0 for dataset metadata and separately CC BY-SA 4.0 for the
ontology. The [ontology publisher README](https://github.com/audioset/ontology)
confirms Google Inc., Dan Ellis, v1 2017-03-06 and CC BY-SA 4.0. Preserve these
separate attributions when copying `labels.csv` and `ontology.json`. Keep an
unchanged ontology under its existing terms; any later ontology adaptation
needs the applicable [ShareAlike terms](https://creativecommons.org/licenses/by-sa/4.0/legalcode.en).

## Remaining limits

Rights evidence is about the exact released weights, repository code and
supporting metadata. It does not grant rights to AudioSet's source recordings,
benchmark audio or uploaded songs. It does not establish unseen recording
generalization, local instrument/voice accuracy, calibrated absence, or a
completed sound-worker/fusion gate. The evaluation still needs its separate
frozen inputs, actual execution, resource receipts and source/model identities.
