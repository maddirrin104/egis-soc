"""Inspect actual pinned tokenizer retention without changing model/configuration."""
import argparse
import json
from pathlib import Path
from transformers import AutoTokenizer
from egis_soc.development_v2 import MODEL_ID, MODEL_REVISION


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    tokenizer=AutoTokenizer.from_pretrained(MODEL_ID,revision=MODEL_REVISION,
        trust_remote_code=False,local_files_only=True)
    premise='Background message. '*650+' The service stopped.'
    claim='The service stopped.'
    full=tokenizer(premise,claim,truncation=False)
    cut=tokenizer(premise,claim,truncation=True,max_length=512)
    retained=tokenizer.decode([token for token,seq in zip(cut['input_ids'],cut.sequence_ids()) if seq==0])
    result=dict(model_id=MODEL_ID,revision=MODEL_REVISION,original_tokens=len(full['input_ids']),
        retained_tokens=len(cut['input_ids']),decisive_premise_tail_retained='The service stopped.' in retained,
        candidate_policy='REJECT_OVER_512_BEFORE_INFERENCE_NO_SILENT_FIELD_DROPPING')
    with args.output.open('x',encoding='utf-8') as stream: json.dump(result,stream,indent=2)
    print(json.dumps(result))

if __name__=='__main__': main()
