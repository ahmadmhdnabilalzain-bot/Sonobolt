# Installed DrumSep refinement attribution and rights limits

This opt-in adapter uses the administratively installed OpenMIRLab
`mdxnet-infer` revision `cb4779eedeca4f55ba498df8e234e2b5f4b90aaf`:

- Source: https://github.com/openmirlab/mdxnet-infer/tree/cb4779eedeca4f55ba498df8e234e2b5f4b90aaf
- Code license: https://github.com/openmirlab/mdxnet-infer/blob/cb4779eedeca4f55ba498df8e234e2b5f4b90aaf/LICENSE
- MDX23C architecture ancestry: ZFTurbo Music-Source-Separation-Training and
  KUIELab TFC-TDF v3, as described by the package. Retain the dependency's
  original license and copyright notices when distributing its code.

No upstream source is vendored by this proposal. The adapter's paired-config,
tensor-state and private-input/native-output checks are adapted from DJAI's
reviewed development five-head provider, source
`6b48a70eabf7b8d6e6dd379768ae14c80a1de2a4`. There are no runtime development
imports or Git-checkout dependencies. Fourteen installed source-leaf hashes
are pinned in the canonical model module.

The jarredou five-component checkpoint and paired configuration are obtained
only by the explicit installer from the already reviewed public mirror:

- https://huggingface.co/xavriley/source_separation_mirror/resolve/da6dc5af5458a296e04cbf52b97babced90eb908/drumsep_5stems_mdx23c_jarredou.ckpt
- https://huggingface.co/xavriley/source_separation_mirror/resolve/da6dc5af5458a296e04cbf52b97babced90eb908/config_mdx23c_drumsep2025.yaml

Checkpoint SHA256:
`1f8e636fb674b88a52c8399fde9a4ebe2b72b065ca07eed4e03ab1c9f0bfb2e0`.
Configuration SHA256:
`d2962f43d6682e8ea84e77fb50a2680e4641ba1749ee95f8ea6e96bba3278944`.
The original author release was unavailable during the prior finite research;
mirror availability and a code/mirror MIT label do not establish the original
checkpoint's commercial license. **Commercial weight eligibility remains
unestablished.** No weights are committed or included in the application wheel.

The packaged SW recipe JSON is model/source-contract metadata for the existing
BS-Rofo-SW-Fixed six-head producer at MSST revision
`5a3e16d1f7e6ac489bddbeb25069595527e170ce`. It contains no recording, reference
signal, corpus case or customer information. The adapter does not install or
run that broad model. It retains its declared source/config/weight identities
solely to refuse incompatible saved-stem inputs. Input-file processing and
distribution rights remain the caller's responsibility.

Raw refinement outputs are not mastered audio. Source attribution, finite
native geometry, numerical equality or a reconstructing residual is not
independent clean-isolation, vocal-presence or professional-mix approval.
