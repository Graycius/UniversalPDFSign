"""Evidence-based validation. Never use a user-supplied signing date as proof."""
import asyncio

def indication(result):
    value=getattr(result,'ades_subindic',None)
    return getattr(value,'name',None) or str(value)

def evidence_summary(result):
    from pyhanko.sign.validation.ades import AdESPassed
    archive=getattr(result,'oldest_evidence_record_timestamp',None)
    ts=getattr(result,'signature_timestamp_status',None)
    trusted_ts=ts is not None and ts.ades_subindic==AdESPassed.OK
    proof=archive is not None or trusted_ts
    passed=result.ades_subindic==AdESPassed.OK
    st=getattr(result,'api_status',None)
    integrity=bool(st and st.intact and st.valid and getattr(st,'docmdp_ok',None) is not False)
    best=getattr(result,'best_signature_time',None)
    return {
        'historical_result':('Validazione storica positiva' if proof and passed and integrity else 'Non conclusiva o negativa')+' | '+indication(result),
        'historical_poe':best.isoformat() if proof and best is not None else 'Prova temporale non attestata',
        'historical_archive':archive.isoformat() if archive is not None else 'Non attestata',
        'historical_timestamp':indication(ts) if ts is not None else 'Non attestata',
    }

async def evaluate(sig,spec,timeout=55):
    from pyhanko.sign.validation.ades import ades_lta_validation
    from pyhanko.sign.validation.policy_decl import PdfSignatureValidationSpec
    try:
        result=await asyncio.wait_for(ades_lta_validation(sig,PdfSignatureValidationSpec(signature_validation_spec=spec)),timeout=timeout)
        return evidence_summary(result)
    except Exception as e:
        return {'historical_result':'Non conclusiva: '+type(e).__name__,'historical_poe':'Non attestata','historical_archive':'Non attestata','historical_timestamp':'Non attestata'}
