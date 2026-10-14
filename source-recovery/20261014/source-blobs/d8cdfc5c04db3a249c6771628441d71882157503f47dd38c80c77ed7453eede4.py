"""Stdlib-only QA decision metadata tests; no audio/model or target imports."""
import importlib.util
from pathlib import Path
import unittest
import tempfile
import ast
from types import SimpleNamespace
import json

spec=importlib.util.spec_from_file_location('intro_qa',Path(__file__).with_name('check_intro_signal.py'))
qa=importlib.util.module_from_spec(spec);spec.loader.exec_module(qa)


class Tests(unittest.TestCase):
    def observations(self,score=.1,text=''):
        vocal={'analysis':{'intervals':[{'start_seconds':0,'end_seconds':2,'vocal_score':score}], 'decision_policy':{'presence':.5,'calibrated':False}}}
        phrase={'start_seconds':0,'end_seconds':2,'text':text,'status':'estimated'}
        lyric={'windows':[{'segments':[phrase] if text else []}]}
        return vocal,lyric

    def test_empty_asr_and_low_voice_score_keep_unknown(self):
        vocal,lyric=self.observations()
        result=qa.classify(vocal,lyric,{})
        self.assertEqual(result['vocal_residual_status'],'unknown')
        self.assertFalse(result['voice_clean_verified'])
        self.assertEqual(result['blockers'],[])

    def test_classifier_positive_is_blocker_without_asr(self):
        vocal,lyric=self.observations(score=.7)
        result=qa.classify(vocal,lyric,{})
        self.assertIn('possible_vocal_residual_positive_CNN6_evidence',result['blockers'])
        self.assertFalse(result['voice_clean_verified'])

    def test_recognized_asr_is_positive_even_when_classifier_low(self):
        vocal,lyric=self.observations(text='we found our way home')
        original={'windows':[{'segments':[{'start_seconds':0,'end_seconds':2,'text':'We found our way home!'}]}]}
        result=qa.classify(vocal,lyric,original)
        self.assertIn('possible_recognizable_vocal_residual_ASR_matches_original_copy_window',result['blockers'])
        self.assertEqual(len(result['original_lyric_recurrence_matches']),1)
        self.assertFalse(result['voice_clean_verified'])

    def test_unrelated_asr_does_not_fabricate_original_lyric_match(self):
        vocal,lyric=self.observations(text='the model hallucinated some words')
        result=qa.classify(vocal,lyric,{'windows':[{'segments':[{'text':'we found our way home'}]}]})
        self.assertEqual(result['original_lyric_recurrence_matches'],[])
        self.assertEqual(result['blockers'],[])
        self.assertEqual(result['vocal_residual_status'],'unknown')

    def test_same_lyrics_outside_copied_source_window_do_not_prove_residual(self):
        vocal,lyric=self.observations(text='we found our way home')
        original={'windows':[{'segments':[{'text':'we found our way home','words':[{'text':word,'start_seconds':100+i,'end_seconds':101+i} for i,word in enumerate('we found our way home'.split())]}]}]}
        result=qa.classify(vocal,lyric,original,original_start_seconds=10,original_end_seconds=25)
        self.assertEqual(result['original_lyric_recurrence_matches'],[])
        self.assertEqual(result['blockers'],[])

    def test_selected_model_registry_resolves_declared_parent_alias_only(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary)
            physical=root/'installed-models'/'selected';physical.mkdir(parents=True)
            asset=physical/'weights.bin';asset.write_bytes(b'original selected model bytes')
            alias=root/'logical-models'
            try:
                alias.symlink_to(physical.parent,target_is_directory=True)
            except OSError:
                # Windows host without symlink privilege: a normal registry
                # still exercises fixed filename resolution; alias is peered.
                alias=physical.parent
            path,mapping=qa.physical_model_asset(alias/'selected','weights.bin')
            self.assertEqual(path,asset.resolve())
            self.assertEqual(mapping['physical_path'],str(asset.resolve()))
            self.assertEqual(qa.reference(path)['sha256'],qa.sha(asset))
            with self.assertRaisesRegex(ValueError,'filename'):
                qa.physical_model_asset(alias/'selected','../weights.bin')

    def test_reached_model_binding_loop_cannot_replace_publication_pack_reference(self):
        # Execute the actual selected-model metadata loop and exact publication
        # field expression. No target imports, classifiers, audio or mocks of
        # their numerical behavior are involved in this metadata regression.
        current=Path(qa.__file__)
        old=current.parent/'epochs'/'787c20d4'/'check_intro_signal.py'
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary)
            pack=root/'actual-pack.wav.components.json';pack.write_text('{"actual_pack":true}')
            registries=[]
            for name in ('cnn6','turbo'):
                path=root/name;path.mkdir()
                asset=path/'weights.bin';asset.write_bytes(name.encode())
                ref=qa.reference(asset)
                manifest={'assets':{'weights.bin':{'bytes':ref['bytes'],'sha256':ref['sha256']}}}
                (path/'manifest.json').write_text(json.dumps(manifest))
                registries.append((SimpleNamespace(MODEL_ROOT=path,ASSETS={'weights.bin':None}),manifest))
            def exercise(source):
                tree=ast.parse(source.read_text(encoding='utf-8'))
                main=next(node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name=='main')
                loop=next(node for node in main.body if isinstance(node,ast.For) and isinstance(node.target,ast.Tuple) and [value.id for value in node.target.elts]==['module','manifest_value','names'])
                output=next(node.value for node in main.body if isinstance(node,ast.Assign) and any(isinstance(target,ast.Name) and target.id=='output' for target in node.targets))
                expression=next(value for key,value in zip(output.keys,output.values) if isinstance(key,ast.Constant) and key.value=='component_manifest_reference')
                namespace={'tag':registries[0][0],'tag_manifest':registries[0][1],'turbo':registries[1][0],'turbo_manifest':registries[1][1],'model_aliases':[],'manifest_path':pack,'pack_manifest_path':pack,'physical_model_asset':qa.physical_model_asset,'reference':qa.reference,'bind':lambda ref,decode=False:json.loads(Path(ref['path']).read_text()) if decode else ref}
                exec(compile(ast.fix_missing_locations(ast.Module(body=[loop],type_ignores=[])),str(source),'exec'),namespace)
                return eval(compile(ast.fix_missing_locations(ast.Expression(body=expression)),str(source),'eval'),namespace)
            self.assertNotEqual(exercise(old)['path'],str(pack))
            self.assertEqual(exercise(current),qa.reference(pack))


if __name__=='__main__':unittest.main()
