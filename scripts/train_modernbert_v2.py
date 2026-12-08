"""Data-gated local SFT runner. No download, upload, historical overwrite or test use.

Prepared code is NOT a fine-tuned model. --check validates manifests without
model loading. Training requires actual complete authorized lineage-disjoint data.
"""
import argparse
from collections import Counter
import hashlib
import importlib.metadata
import json
from pathlib import Path
import random
import time

from egis_soc.dataset_v2 import validate_training_populations
from egis_soc.operational_quality import classification

ROOT=Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(Path(path).read_bytes())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path,value):
    with Path(path).open('x',encoding='utf-8') as stream:
        json.dump(value,stream,indent=2,allow_nan=False);stream.write('\n')


def load_manifest(path,role):
    path=Path(path)
    m=read(path)
    if (m.get('partition')!=role or m.get('scope')!='AUTHORIZED_DEVELOPMENT_TRAINING_V2'
            or m.get('evaluation_gold') is not False
            or not m.get('source_admission_evidence_sha256')
            or not m.get('actual_owner_protocol_decision_sha256')
            or m.get('representation')!='frozen_compact_v1'):
        raise ValueError('actual_source_protocol_and_role_manifest_required')
    file=path.parent/m['pairs_file']
    if not file.resolve().is_relative_to(path.parent.resolve()) or file.is_symlink() or sha(file)!=m['pairs_sha256']:
        raise ValueError('training_manifest_binding_failed')
    return [json.loads(line) for line in file.read_bytes().splitlines() if line],m


def check(train_path,validation_path):
    train,tm=load_manifest(train_path,'train')
    val,vm=load_manifest(validation_path,'validation')
    proof=validate_training_populations(train,val)
    # Manifest assertions never authenticate a human or replace the source gate;
    # actual decision/source records must be provided and checked independently.
    return train,val,dict(proof,train_labels=dict(Counter(r['label'] for r in train)),
        validation_labels=dict(Counter(r['label'] for r in val)),
        train_manifest_sha256=sha(train_path),validation_manifest_sha256=sha(validation_path))


def check_exploratory(train_path):
    """Explicit owner-authorized pilot, NOT a replacement for strict validation."""
    rows,manifest=load_manifest(train_path,'train')
    decision_path=Path(manifest['actual_owner_decision_path'])
    decision=read(decision_path)
    if (sha(decision_path)!=manifest['actual_owner_protocol_decision_sha256']
            or decision.get('status')!='OWNER_APPROVED_PROSPECTIVE'
            or decision.get('training',{}).get('exploratory_pilot_without_independent_validation') is not True
            or manifest.get('mode')!='EXPLORATORY_TRAIN_ONLY_NO_VALIDATION'):
        raise PermissionError('explicit_actual_owner_exploratory_authorization_required')
    if not rows or {r['label'] for r in rows}!={'supported','contradicted','insufficient'}:
        raise ValueError('three_class_training_required')
    if len({r['pair_id'] for r in rows})!=len(rows):raise ValueError('duplicate_training_pair_id')
    for row in rows:
        if (row['partition']!='train' or row['parent_partition']!='train'
                or row['source_parent_partition']!='train_designated_grouped'
                or row['lineage_component']!='PDS01_ALL' or row['review_status']!='AUTHORIZED_TRAINING_INPUT'
                or row['annotation_source'] not in {'RULE_DERIVED','HUMAN_REVIEWED_DEV_AI_ASSISTED'}
                or row['evaluation_gold'] is not False or not row['evidence_ids']):
            raise ValueError('exploratory_training_scope_or_label_provenance_invalid')
    return rows,[],{'mode':'EXPLORATORY_TRAIN_ONLY_NO_VALIDATION','train':len(rows),'validation':0,
        'train_labels':dict(Counter(r['label'] for r in rows)),'train_manifest_sha256':sha(train_path),
        'actual_owner_decision_sha256':sha(decision_path),'independent_validation':False,
        'selection_policy':'LAST_PREDECLARED_OPTIMIZER_STEP_NOT_MODEL_SELECTION'}


def check_fixed_schedule(train_path,authority_path,trusted_sha):
    rows,_,proof=check_exploratory(train_path)
    authority=read(authority_path)
    if (sha(authority_path)!=trusted_sha or authority.get('status')!='ACTUAL_OWNER_TASK_AUTHORITY'
            or authority.get('full_fixed_schedule_exploratory') is not True
            or authority.get('training_manifest_sha256')!=sha(train_path)
            or authority.get('hyperparameter_search') is not False
            or authority.get('early_stopping_or_checkpoint_selection') is not False):
        raise PermissionError('actual_bound_full_fixed_schedule_authority_required')
    review_path=Path(authority['quality_review_path'])
    if sha(review_path)!=authority['quality_review_sha256']:
        raise ValueError('quality_review_binding_failed')
    review=read(review_path)
    if (not review.get('eligible_for_fixed_schedule_exploratory_training')
            or review.get('errors') or review['training_manifest_sha256']!=sha(train_path)):
        raise PermissionError('full_training_quality_preflight_failed')
    proof.update(mode='FULL_FIXED_SCHEDULE_EXPLORATORY_NO_VALIDATION',
        schedule_authority_sha256=trusted_sha,quality_review_sha256=sha(review_path),
        selection_policy='LAST_FIXED_EPOCH_NO_HYPERPARAMETER_SELECTION',human_QA_new=0)
    return rows,[],proof


def full_fixed_steps(model,tokenizer,optimizer,encoded,rows,cfg,out,device):
    import torch,psutil,math
    epochs=cfg['epochs'];accum=cfg['gradient_accumulation']
    if not 1<=epochs<=3 or accum not in (4,8):raise ValueError('invalid_predeclared_full_schedule')
    schedules=[]
    for epoch in range(epochs):
        order=list(range(len(rows)));random.Random(cfg['seed']+epoch).shuffle(order);schedules.append(order)
    write(out/'full-schedule.json',{'epochs':epochs,'samples_per_epoch':len(rows),
        'pair_ids_by_epoch':[[rows[i]['pair_id'] for i in order] for order in schedules],
        'expected_optimizer_steps':epochs*math.ceil(len(rows)/accum),
        'initialized_from_original_not_pilot':True,'schedule_frozen_before_losses':True})
    started=time.perf_counter();steps=[];all_losses=[];epoch_records=[];samples_seen=0
    for epoch,order in enumerate(schedules):
        model.train();optimizer.zero_grad(set_to_none=True);losses=[];group_started=time.perf_counter()
        for index,position in enumerate(order):
            features,label=encoded[position]
            loss=model(**{k:v.to(device) for k,v in features.items()},labels=torch.tensor([label],device=device)).loss
            if not torch.isfinite(loss):raise RuntimeError('NONFINITE_FULL_TRAINING_LOSS')
            value=float(loss.detach());losses.append(value);all_losses.append(value);samples_seen+=1
            group_start=(index//accum)*accum;group_size=min(accum,len(order)-group_start)
            (loss/group_size).backward()
            if (index+1)%accum and index+1!=len(order):continue
            norm=torch.nn.utils.clip_grad_norm_(model.parameters(),cfg['gradient_clip_norm'])
            if not torch.isfinite(norm):raise RuntimeError('NONFINITE_FULL_GRADIENT')
            update_started=time.perf_counter();optimizer.step();optimizer.zero_grad(set_to_none=True)
            info=psutil.Process().memory_info()
            state_bytes=sum(v.numel()*v.element_size() for state in optimizer.state.values() for v in state.values() if isinstance(v,torch.Tensor))
            record={'optimizer_step':len(steps)+1,'epoch':epoch+1,'samples_seen':samples_seen,
                'epoch_samples_seen':index+1,'mean_group_loss':sum(losses[-group_size:])/group_size,
                'gradient_l2_before_clip':float(norm),'gradient_finite':True,
                'learning_rate':optimizer.param_groups[0]['lr'],'group_seconds':time.perf_counter()-group_started,
                'optimizer_update_seconds':time.perf_counter()-update_started,
                'optimizer_tensor_bytes':state_bytes,'process_rss_bytes':info.rss,
                'peak_wset_bytes':getattr(info,'peak_wset',None)}
            steps.append(record);write(out/f'full-step-{len(steps):04d}.json',record)
            print(json.dumps(record),flush=True);group_started=time.perf_counter()
        ep={'epoch':epoch+1,'samples':len(order),'mean_training_loss':sum(losses)/len(losses),
            'optimizer_steps_completed':len(steps),'validation_loss':None,'model_selection':False}
        epoch_records.append(ep);write(out/f'full-epoch-{epoch+1:02d}.json',ep)
    assert samples_seen==epochs*len(rows)
    checkpoint=out/f'checkpoint-full-epoch-{epochs:02d}';model.eval()
    probe={k:v.to(device) for k,v in encoded[schedules[0][0]][0].items()}
    with torch.inference_mode():before=model(**probe).logits.detach().cpu()
    model.save_pretrained(checkpoint,safe_serialization=True);tokenizer.save_pretrained(checkpoint)
    from transformers import AutoConfig,AutoModelForSequenceClassification
    reload_cfg=AutoConfig.from_pretrained(checkpoint,local_files_only=True,trust_remote_code=False);reload_cfg.reference_compile=False
    reloaded=AutoModelForSequenceClassification.from_pretrained(checkpoint,config=reload_cfg,
        local_files_only=True,trust_remote_code=False,use_safetensors=True,dtype=torch.float32,
        attn_implementation='eager').to(device);reloaded.eval()
    with torch.inference_mode():after=reloaded(**probe).logits.detach().cpu()
    if not torch.allclose(before,after,rtol=1e-6,atol=1e-6):raise RuntimeError('FULL_CHECKPOINT_RELOAD_MISMATCH')
    weight_sha=sha(checkpoint/'model.safetensors');info=psutil.Process().memory_info()
    result={'status':'FULL_FIXED_SCHEDULE_EXPLORATORY_TRAINING_COMPLETED_NOT_VALIDATED',
        'mode':cfg['mode'],'optimizer_steps':len(steps),'samples_seen':samples_seen,
        'unique_samples_seen':len(rows),'training_population':len(rows),'epochs_completed':epochs,
        'class_counts_per_epoch':dict(Counter(r['label'] for r in rows)),
        'mean_training_loss':sum(all_losses)/len(all_losses),'epoch_training_losses':[e['mean_training_loss'] for e in epoch_records],
        'seconds_loop_save_reload':time.perf_counter()-started,'peak_wset_bytes_through_reload':getattr(info,'peak_wset',None),
        'optimizer_tensor_bytes':max(s['optimizer_tensor_bytes'] for s in steps),
        'checkpoint':checkpoint.name,'candidate_weights_sha256':weight_sha,
        'candidate_model_id':cfg['candidate_model_id'],'reload_logits_allclose':True,
        'checkpoint_selection':'LAST_PREDECLARED_FULL_EPOCH_NO_VALIDATION_SELECTION',
        'initialized_from_original_not_pilot':True,'validation_loss':None,'validation_metrics':None,
        'generalization_claim':False,'automatic_admission':False,'human_QA_completed_new':0,
        'optimizer_state_saved':False,'hyperparameter_search':False}
    write(out/'result.json',result)


def exploratory_steps(model,tokenizer,optimizer,encoded,rows,cfg,out,device):
    import torch
    import psutil
    order=list(range(len(encoded)));random.Random(cfg['seed']).shuffle(order)
    max_steps=cfg['max_optimizer_steps'];accum=cfg['gradient_accumulation']
    if not 1<=max_steps<=16 or len(encoded)<max_steps*accum:
        raise ValueError('bounded_pilot_requires_enough_original_training_examples')
    order=order[:max_steps*accum]
    write(out/'pilot-schedule.json',{'pair_ids':[rows[i]['pair_id'] for i in order],
        'max_optimizer_steps':max_steps,'selection_before_losses':True,'training_manifest_population':len(rows)})
    model.train();optimizer.zero_grad(set_to_none=True);steps=[];losses=[];started=time.perf_counter();group_start=started
    for index,position in enumerate(order):
        inputs,label=encoded[position]
        loss=model(**{k:v.to(device) for k,v in inputs.items()},labels=torch.tensor([label],device=device)).loss
        if not torch.isfinite(loss):raise RuntimeError('NONFINITE_PILOT_LOSS')
        losses.append(float(loss.detach()));(loss/accum).backward()
        if (index+1)%accum:continue
        norm=torch.nn.utils.clip_grad_norm_(model.parameters(),cfg['gradient_clip_norm'])
        if not torch.isfinite(norm):raise RuntimeError('NONFINITE_GRADIENT_NO_OPTIMIZER_UPDATE')
        step_start=time.perf_counter();optimizer.step();optimizer.zero_grad(set_to_none=True)
        state_bytes=sum(v.numel()*v.element_size() for state in optimizer.state.values() for v in state.values() if isinstance(v,torch.Tensor))
        info=psutil.Process().memory_info();step=len(steps)+1
        record={'optimizer_step':step,'mean_microbatch_loss':sum(losses[-accum:])/accum,
            'gradient_global_l2_before_clip':float(norm),'gradient_finite':True,
            'optimizer_update_seconds':time.perf_counter()-step_start,'group_seconds':time.perf_counter()-group_start,
            'optimizer_tensor_bytes':state_bytes,'process_rss_bytes':info.rss,
            'peak_wset_bytes':getattr(info,'peak_wset',None),'samples_seen':index+1}
        steps.append(record);write(out/f'pilot-step-{step:03d}.json',record)
        print(json.dumps(record),flush=True);group_start=time.perf_counter()
    checkpoint=out/'checkpoint-last-fixed-step';model.eval()
    probe={k:v.to(device) for k,v in encoded[order[0]][0].items()}
    with torch.inference_mode():before=model(**probe).logits.detach().cpu()
    model.save_pretrained(checkpoint,safe_serialization=True);tokenizer.save_pretrained(checkpoint)
    from transformers import AutoConfig,AutoModelForSequenceClassification
    config=AutoConfig.from_pretrained(checkpoint,local_files_only=True,trust_remote_code=False);config.reference_compile=False
    reloaded=AutoModelForSequenceClassification.from_pretrained(checkpoint,config=config,local_files_only=True,
        trust_remote_code=False,use_safetensors=True,dtype=torch.float32,attn_implementation='eager').to(device)
    reloaded.eval()
    with torch.inference_mode():after=reloaded(**probe).logits.detach().cpu()
    if not torch.allclose(before,after,rtol=1e-6,atol=1e-6):raise RuntimeError('CHECKPOINT_RELOAD_LOGITS_MISMATCH')
    write(out/'result.json',{'status':'EXPLORATORY_SFT_OPTIMIZER_STEPS_COMPLETED_NOT_VALIDATED',
        'optimizer_steps':len(steps),'samples_seen':len(order),'training_population':len(rows),
        'seen_class_counts':dict(Counter(rows[i]['label'] for i in order)),
        'mean_training_loss':sum(losses)/len(losses),'first_step_loss':steps[0]['mean_microbatch_loss'],
        'last_step_loss':steps[-1]['mean_microbatch_loss'],'seconds':time.perf_counter()-started,
        'peak_wset_bytes':max(s['peak_wset_bytes'] or 0 for s in steps),
        'checkpoint':checkpoint.name,'candidate_weights_sha256':sha(checkpoint/'model.safetensors'),
        'reload_logits_allclose':True,'checkpoint_selection':'LAST_FIXED_STEP_NO_EARLY_STOPPING_NO_MODEL_SELECTION',
        'validation_loss':None,'validation_metrics':None,'generalization_claim':False,
        'automatic_admission':False,'human_QA_completed_new':0,'optimizer_state_saved':False})


def train_model(args):
    pilot=getattr(args,'exploratory_pilot',False)
    fixed=getattr(args,'fixed_schedule_exploratory',False)
    if fixed:train,val,proof=check_fixed_schedule(args.train_manifest,args.schedule_authority,args.trusted_schedule_sha256)
    else:train,val,proof=check_exploratory(args.train_manifest) if pilot else check(args.train_manifest,args.validation_manifest)
    cfg=read(args.config)
    if cfg['model_id']!='tasksource/ModernBERT-base-nli' or cfg['revision']!='de4ab7e77845098b7fab7f6ab9d370ddff27b19c':
        raise ValueError('exact_historical_initialization_required')
    if cfg['batch_size']!=1 or cfg['max_length']!=2048 or cfg['method']!='FULL_SUPERVISED_FINE_TUNING':
        raise ValueError('unsupported_training_configuration')
    if cfg.get('automatic_admission') is not False:
        raise ValueError('automatic_admission_forbidden')
    if pilot and cfg.get('mode')!='EXPLORATORY_TRAIN_ONLY_NO_VALIDATION':
        raise ValueError('separate_explicit_pilot_configuration_required')
    if fixed:
        authority=read(args.schedule_authority)
        if (cfg.get('mode')!='FULL_FIXED_SCHEDULE_EXPLORATORY_NO_VALIDATION'
                or cfg.get('schedule_authority_sha256')!=args.trusted_schedule_sha256
                or any(cfg[k]!=authority[k] for k in ['epochs','learning_rate','gradient_accumulation'])):
            raise ValueError('fixed_configuration_must_match_actual_bound_schedule')
    import torch
    from transformers import AutoConfig,AutoTokenizer,AutoModelForSequenceClassification
    if args.device=='cuda' and not torch.cuda.is_available():
        raise RuntimeError('CUDA_NOT_AVAILABLE_NO_CPU_FALLBACK')
    torch.set_num_threads(cfg['torch_threads'])
    torch.manual_seed(cfg['seed']);random.seed(cfg['seed'])
    torch.use_deterministic_algorithms(True)
    model_path=Path(args.model_path or cfg['model_path'])
    if not cfg.get('initial_file_sha256') or 'model.safetensors' not in cfg['initial_file_sha256']:
        raise ValueError('exact_initial_weights_and_tokenizer_pins_required')
    for name,expected_digest in cfg['initial_file_sha256'].items():
        path=model_path/name
        if not path.resolve().is_relative_to(model_path.resolve()) or sha(path)!=expected_digest:
            raise ValueError('initial_model_or_tokenizer_bytes_changed')
    c=AutoConfig.from_pretrained(model_path,local_files_only=True,trust_remote_code=False)
    expected={0:'entailment',1:'neutral',2:'contradiction'}
    if {int(k):v.lower() for k,v in c.id2label.items()}!=expected or c.max_position_embeddings!=2048:
        raise ValueError('model_label_or_context_drift')
    tokenizer=AutoTokenizer.from_pretrained(model_path,local_files_only=True,trust_remote_code=False)
    c.reference_compile=False
    label_ids={'supported':0,'insufficient':1,'contradicted':2}
    def encode(rows):
        encoded=[]
        for row in rows:
            features=tokenizer(row['premise'],row['claim'],truncation=False,return_tensors='pt')
            if features['input_ids'].shape[1]>cfg['max_length']:
                # No label/evidence/claim trimming, no favorable sample drop.
                raise ValueError('original_population_over_budget_revise_versioned_dataset_before_training')
            encoded.append((features,label_ids[row['label']]))
        return encoded
    train_encoded,val_encoded=encode(train),encode(val)
    out=Path(args.output)
    approved_root=Path(args.output_root).resolve()
    if (not out.resolve().is_relative_to(approved_root) or out.resolve()==approved_root
            or out.resolve().is_relative_to(ROOT) or out.resolve().is_relative_to(model_path.resolve())
            or out.exists() or out.is_symlink() or any(p.is_symlink() or p.is_junction() for p in out.parents)):
        raise ValueError('new_nonlinked_output_required')
    out.mkdir(parents=True,exist_ok=False)
    source_weights={p.name:sha(p) for p in model_path.glob('*.safetensors')}
    write(out/'lock.json',{'configuration':cfg,'data':proof,'initial_weights_sha256':source_weights,
        'runner_sha256':sha(__file__),'device':args.device,'dependencies':{
            n:importlib.metadata.version(n) for n in ('torch','transformers','safetensors')},
        'no_test_access':True,'automatic_admission':False})
    model=AutoModelForSequenceClassification.from_pretrained(model_path,config=c,
        local_files_only=True,trust_remote_code=False,use_safetensors=True,dtype=torch.float32,
        attn_implementation='eager').to(args.device)
    if cfg['gradient_checkpointing']:
        if not model.supports_gradient_checkpointing:
            raise ValueError('gradient_checkpointing_not_supported')
        model.gradient_checkpointing_enable()
    optimizer=torch.optim.AdamW(model.parameters(),lr=cfg['learning_rate'])
    if fixed:
        full_fixed_steps(model,tokenizer,optimizer,train_encoded,train,cfg,out,args.device)
        assert source_weights=={p.name:sha(p) for p in model_path.glob('*.safetensors')}
        write(out/'frozen-initial-weights-verification.json',{'unchanged':True,'weights_sha256':source_weights})
        import psutil
        write(out/'completion.json',{'initial_weights_unchanged':True,'process_peak_bytes_through_final_source_verification':getattr(psutil.Process().memory_info(),'peak_wset',None)})
        return
    if pilot:
        exploratory_steps(model,tokenizer,optimizer,train_encoded,train,cfg,out,args.device)
        assert source_weights=={p.name:sha(p) for p in model_path.glob('*.safetensors')}
        write(out/'frozen-initial-weights-verification.json',{'unchanged':True,'weights_sha256':source_weights})
        return
    best=None;bad_epochs=0;history=[];optimizer_steps=0;selected_checkpoint=None
    reverse={0:'supported',1:'insufficient',2:'contradicted'}
    for epoch in range(cfg['epochs']):
        started=time.perf_counter();model.train();optimizer.zero_grad(set_to_none=True)
        order=list(range(len(train_encoded)));random.Random(cfg['seed']+epoch).shuffle(order)
        losses=[]
        for index,position in enumerate(order):
            inputs,label=train_encoded[position]
            batch={k:v.to(args.device) for k,v in inputs.items()}
            loss=model(**batch,labels=torch.tensor([label],device=args.device)).loss
            if not torch.isfinite(loss):
                raise RuntimeError('NONFINITE_TRAINING_LOSS')
            losses.append(float(loss.detach()))
            # Normalize the last accumulation group by its actual size.
            start=(index//cfg['gradient_accumulation'])*cfg['gradient_accumulation']
            group_size=min(cfg['gradient_accumulation'],len(order)-start)
            (loss/group_size).backward()
            if (index+1)%cfg['gradient_accumulation']==0 or index+1==len(order):
                torch.nn.utils.clip_grad_norm_(model.parameters(),cfg['gradient_clip_norm'])
                optimizer.step();optimizer.zero_grad(set_to_none=True);optimizer_steps+=1
        model.eval();preds=[]
        with torch.inference_mode():
            for inputs,_ in val_encoded:
                logits=model(**{k:v.to(args.device) for k,v in inputs.items()}).logits
                preds.append(reverse[int(logits[0].argmax())])
        metrics=classification([r['label'] for r in val],preds)
        correct=sum(r['label']==p for r,p in zip(val,preds))
        metrics['accuracy']={'numerator':correct,'denominator':len(val),'value':correct/len(val)}
        key=(metrics['macro_f1'],-metrics['false_support']['value'],-metrics['false_contradiction']['value'])
        row={'epoch':epoch+1,'mean_training_loss':sum(losses)/len(losses),
            'validation':metrics,'optimizer_steps':optimizer_steps,'seconds':time.perf_counter()-started}
        history.append(row);write(out/f'epoch-{epoch+1:02d}.json',row)
        improved=best is None or key>best
        if improved:
            best=key;bad_epochs=0
            checkpoint=out/f'checkpoint-epoch-{epoch+1:02d}'
            model.save_pretrained(checkpoint,safe_serialization=True)
            tokenizer.save_pretrained(checkpoint)
            selected_checkpoint=checkpoint.name
        else:
            bad_epochs+=1
        if bad_epochs>=cfg['early_stopping_patience']:
            break
    assert source_weights=={p.name:sha(p) for p in model_path.glob('*.safetensors')}
    write(out/'result.json',{'status':'TRAINED_DEVELOPMENT_CANDIDATE_NOT_VALIDATED_ADOPTION',
        'epochs_completed':len(history),'optimizer_steps':optimizer_steps,'best_selection_tuple':best,
        'automatic_admission':False,'historical_weights_unchanged':True,'test_metrics':None,
        'checkpoint_selection':'DEVELOPMENT_VALIDATION_ONLY'})
    write(out/'selected-checkpoint.json',{'checkpoint':selected_checkpoint,'selection_tuple':best})


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--train-manifest',type=Path,required=True)
    p.add_argument('--validation-manifest',type=Path)
    p.add_argument('--config',type=Path,default=ROOT/'configs/modernbert-domain-adaptation-v2-proposed.json')
    p.add_argument('--check',action='store_true')
    p.add_argument('--device',choices=['cpu','cuda'],default='cuda')
    p.add_argument('--output',type=Path)
    p.add_argument('--output-root',type=Path)
    p.add_argument('--model-path',type=Path)
    p.add_argument('--exploratory-pilot',action='store_true',help='Requires actual owner pilot authority; no validation or acceptance claim')
    p.add_argument('--fixed-schedule-exploratory',action='store_true')
    p.add_argument('--schedule-authority',type=Path)
    p.add_argument('--trusted-schedule-sha256')
    args=p.parse_args()
    if args.exploratory_pilot and args.fixed_schedule_exploratory:p.error('choose one explicit exploratory mode')
    if args.fixed_schedule_exploratory and (args.schedule_authority is None or args.trusted_schedule_sha256 is None):
        p.error('full fixed schedule requires actual --schedule-authority and --trusted-schedule-sha256')
    if not args.exploratory_pilot and not args.fixed_schedule_exploratory and args.validation_manifest is None:
        p.error('strict training still requires --validation-manifest; pilot requires explicit --exploratory-pilot')
    if args.check:
        if args.fixed_schedule_exploratory:_,_,proof=check_fixed_schedule(args.train_manifest,args.schedule_authority,args.trusted_schedule_sha256)
        else:_,_,proof=check_exploratory(args.train_manifest) if args.exploratory_pilot else check(args.train_manifest,args.validation_manifest)
        print(json.dumps(proof))
    else:
        if args.output is None or args.output_root is None:p.error('--output NEW_FOLDER and --output-root APPROVED_PRIVATE_PARENT required for actual training')
        train_model(args)
