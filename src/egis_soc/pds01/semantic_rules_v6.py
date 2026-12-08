"""Source-role proofs over fixed cited events. Missing evidence is never refutation."""
from dataclasses import asdict, dataclass
import ipaddress
import ntpath
import re

from egis_soc.dataset_d import nanoseconds
from egis_soc.pds01.evidence_nli_compact_v1 import checked_events
from egis_soc.pds01.natural_claim_adapter_v2 import NaturalClaimAdapter

VERSION = 'soc-semantic-rules-6-development'
SYSMON = 'Microsoft-Windows-Sysmon'
SECURITY = 'Microsoft-Windows-Security-Auditing'
EVENT_ACTIONS = {1:'process_creation',3:'network_connection',7:'module_load',11:'file_creation',13:'registry_set',22:'dns_query'}
NUMERIC = {'event_id','ProcessId','ParentProcessId','DestinationPort','SourcePort','LogonType'}
PATHS = {'Image','Image_name','ImageLoaded','ParentImage','TargetFilename','TargetObject'}
CASE_INSENSITIVE = {'host','provider','User','TargetUserName','ProcessGuid','ParentProcessGuid','Protocol','Signature'}


@dataclass(frozen=True)
class RuleDecision:
    prediction: str
    applicable: bool
    reason: str
    evidence_ids: tuple
    trace: tuple
    extraction: object

    @property
    def record(self):
        return asdict(self)


def equivalent(field, actual, asserted):
    if actual is None or str(actual) in {'','-','[REDACTED]'}:
        return None
    actual, asserted = str(actual), str(asserted)
    if field in NUMERIC:
        try: return int(actual,16 if actual.lower().startswith('0x') else 10)==int(asserted,16 if asserted.lower().startswith('0x') else 10)
        except ValueError: return None
    if field in PATHS:
        # Prose basename asserts less specificity than a fully qualified path.
        a,b=ntpath.normpath(actual).casefold(),ntpath.normpath(asserted).casefold()
        return (ntpath.basename(a)==b if '\\' not in b and '/' not in b else a==b)
    if field.endswith('Ip') or field=='IpAddress':
        try: return ipaddress.ip_address(actual)==ipaddress.ip_address(asserted)
        except ValueError: return None
    if field in CASE_INSENSITIVE or field.startswith('hash.'):
        return actual.casefold()==asserted.casefold()
    if field in {'Signed','Initiated'}:
        return actual.casefold()==asserted.casefold()
    return actual==asserted


def field_value(event, field):
    data=event['event_data']
    if field.startswith('hash.'):
        # Hashes belong to the event's typed object, checked separately below.
        hashes=dict(re.findall(r'(MD5|SHA1|SHA256|IMPHASH)=([A-Fa-f0-9]+)',str(data.get('Hashes',''))))
        return hashes.get(field[5:])
    if field=='DWORD':
        m=re.fullmatch(r'DWORD \((0x[0-9a-fA-F]+)\)',str(data.get('Details','')))
        return int(m[1],16) if m else None
    if field=='Image_name': return data.get('Image')
    return event.get(field) if field in {'host','provider','event_id','evidence_id','source_ref'} else data.get(field)


def time_match(event, value):
    try: target=nanoseconds(value)
    except (ValueError,TypeError): return None,[]
    bases=[]
    for field,observed in [('recorded_timestamp_utc',event.get('timestamp_utc')),('data.UtcTime',event['event_data'].get('UtcTime'))]:
        if observed is None: continue
        # Sysmon UtcTime is explicitly UTC by schema, not a guessed host zone.
        if field=='data.UtcTime': observed=str(observed).replace(' ','T')+'+00:00' if not re.search(r'(?:Z|[+-]\d\d:\d\d)$',str(observed)) else observed
        try:
            if nanoseconds(observed)==target: bases.append(field)
        except (ValueError,TypeError): pass
    return bool(bases),bases


def _event_atom(atom,event):
    selectors=[]
    for field,value in atom.selectors:
        if field=='timestamp':
            yes,bases=time_match(event,value)
            selectors.append({'field':field,'match':yes,'matching_clock_bases':bases})
        else:
            selectors.append({'field':field,'match':equivalent(field,field_value(event,field),value)})
    if not all(x['match'] is True for x in selectors):
        return {'evidence_id':event['evidence_id'],'prediction':'insufficient','reason':'ENTITY_OR_TIME_SCOPE_UNBOUND','selectors':selectors,'direct_refutation':False}
    action=atom.action; code=event.get('event_id'); provider=event.get('provider')
    reason=None; attributes=list(atom.attributes)
    if action=='aggregate' or action=='observation': pass
    elif action in {'service_configuration_inference','inferred_capability'}:
        reason='OBSERVATION_DOES_NOT_PROVE_CONFIGURATION_OR_CAPABILITY'
    elif action in {'process_hash','process_signature'} and provider==SYSMON and code==7:
        reason='MODULE_ATTRIBUTES_ARE_NOT_PROCESS_ATTRIBUTES'
    elif action in {'process_creation','process_parent','process_hash','process_signature'}:
        if provider!=SYSMON or code!=1: reason='PROCESS_CREATION_NOT_OBSERVED'
    elif action=='module_load' or action=='module_attribute':
        if provider!=SYSMON or code!=7: reason='MODULE_LOAD_NOT_OBSERVED'
    elif action=='process_attribute':
        if provider!=SYSMON or code not in {1,3,7,11,13,22}: reason='PROCESS_ROLE_UNVERIFIED'
    elif action in {'network_connection','network_initiation','network_direction'}:
        if provider!=SYSMON or code!=3: reason='NETWORK_EVENT_NOT_OBSERVED'
        elif action=='network_initiation': attributes.append(('Initiated','true'))
        elif action=='network_direction': reason='LOCAL_INITIATION_FLAG_DOES_NOT_PROVE_REMOTE_CONNECTION_DIRECTION'
    elif action=='registry_set':
        if provider!=SYSMON or code!=13: reason='REGISTRY_SET_NOT_OBSERVED'
        else: attributes.append(('EventType','SetValue'))
    elif action in {'logon_success','logon_failure'}:
        expected=4624 if action=='logon_success' else 4625
        if provider!=SECURITY or code not in {4624,4625}: reason='AUTHENTICATION_OUTCOME_NOT_OBSERVED'
        else: attributes.append(('event_id',str(expected)))
    else: reason='UNSUPPORTED_EVENT_SEMANTICS'
    components=[]
    for field,value in attributes:
        actual=field_value(event,field)
        if field=='DWORD':
            try: yes=None if actual is None else actual==int(value,16)
            except ValueError: yes=None
        else: yes=equivalent(field,actual,value)
        components.append({'field':field,'match':yes,'json_pointer':('/'+field if field in {'host','provider','event_id'} else '/event_data/'+('Hashes' if field.startswith('hash.') else 'Details' if field=='DWORD' else field))})
    if reason: pred='insufficient'
    elif any(x['match'] is None for x in components): pred='insufficient'; reason='MISSING_DECISIVE_FIELD'
    elif any(x['match'] is False for x in components): pred='contradicted'; reason='DIRECT_SAME_EVENT_FIELD_REFUTATION'
    else: pred='supported'; reason='ALL_TYPED_ATTRIBUTES_AND_SCOPE_MATCH'
    return {'evidence_id':event['evidence_id'],'prediction':pred,'reason':reason,'selectors':selectors,'components':components,'direct_refutation':pred=='contradicted'}


class SemanticRules:
    def __init__(self,adapter=None):
        self.adapter=adapter or NaturalClaimAdapter()

    def evaluate(self,request,*,families='full'):
        if families not in {'full','adapter_only'}: raise ValueError('FIXED_RULE_ABLATION_REQUIRED')
        extraction=self.adapter.extract(request.pair.pair_id,request.pair.claim)
        try: events=checked_events(request)
        except PermissionError:
            return RuleDecision('insufficient',True,'SECURITY_GATE',(),(),extraction)
        mentioned=set(re.findall(r'\bREAL-EV3-[A-Z2-7]+\b',request.pair.claim))
        if mentioned-set(request.citation_ids):
            return RuleDecision('insufficient',True,'UNSUPPLIED_CLAIM_REFERENCE',(),(),extraction)
        if extraction.status!='VALID_FULL' or not extraction.atoms:
            return RuleDecision('insufficient',False,'UNPARSEABLE_OR_INCOMPLETE_CLAIM',(),(),extraction)
        if families=='adapter_only' and any(a.action not in {'observation','temporal'} for a in extraction.atoms):
            return RuleDecision('insufficient',False,'NEW_SEMANTIC_FAMILY_DISABLED',(),(),extraction)
        trace=[]; preds=[]; contributing=set()
        for atom in extraction.atoms:
            if atom.temporal_order:
                left,relation,right=atom.temporal_order; found={e['evidence_id']:e for e in events}; pred='insufficient'
                if left in found and right in found and left!=right:
                    try:
                        x,y=(nanoseconds(found[k]['timestamp_utc']) for k in (left,right))
                        pred='supported' if (x<y if relation=='before' else x>y) else 'contradicted'
                    except (ValueError,TypeError): pass
                rows=[{'prediction':pred,'reason':'EXPLICIT_RECORD_CLOCK_ORDER','evidence_ids':[left,right]}]
                if pred!='insufficient': contributing.update((left,right))
            else:
                rows=[_event_atom(atom,e) for e in events]
                states=[r['prediction'] for r in rows]
                if atom.quantifier=='all_cited':
                    pred='supported' if len(events)==atom.cardinality and all(p=='supported' for p in states) else 'insufficient'
                elif 'supported' in states and 'contradicted' in states:
                    pred='insufficient'  # unresolved witnesses; never choose a convenient one
                elif 'supported' in states: pred='supported'
                # An existential over several records cannot be disproved by one mismatch.
                elif len(rows)==1 and states==['contradicted']: pred='contradicted'
                else: pred='insufficient'
                contributing.update(r['evidence_id'] for r in rows if r['prediction']==pred and pred!='insufficient')
            trace.append({'action':atom.action,'span':[atom.start,atom.end],'prediction':pred,'witnesses':rows})
            preds.append(pred)
        unique=set(preds)
        # Mixed S/C or any unresolved atom requires parent adjudication, not C.
        prediction='supported' if unique=={'supported'} else 'contradicted' if unique=={'contradicted'} else 'insufficient'
        return RuleDecision(prediction,True,'FULL_SOURCE_PROOF' if prediction=='supported' else 'DIRECT_REFUTATION' if prediction=='contradicted' else 'UNRESOLVED_OR_MIXED_PARENT',tuple(sorted(contributing)),tuple(trace),extraction)
