# -*- coding: utf-8 -*-
"""使用附件的原12项校验规则；正式GNB计算仍在元器执行。"""
import json
from pathlib import Path
from gnb_qc import main as normalize
from gnb_eligibility import main as applicable

ROOT = Path(__file__).resolve().parent
SCHEMA = json.loads((ROOT / 'form_schema.json').read_text(encoding='utf-8'))
MANIFEST = json.loads((ROOT / 'integration_manifest.json').read_text(encoding='utf-8'))
MESSAGES = json.loads((ROOT / 'workflow_messages.json').read_text(encoding='utf-8'))
FIELDS = SCHEMA['fields']
BY_KEY = {f['key']:f for f in FIELDS}
GROUPS = [('基本信息与身体测量',['age','gender','height','weight']),
          ('吸烟与既往健康情况',['smoking','diabetes','htn','hld']),
          ('饮酒、活动、睡眠与胸痛史',['drinking','exercise','sleep','chestpain'])]
assert [k for _,keys in GROUPS for k in keys] == [f['key'] for f in FIELDS]

def validate_form(values):
    if not isinstance(values,dict):
        return {'status':'validation_error','raw':{},'errors':['请填写12项问卷。']}
    extras = set(values)-set(BY_KEY)
    raw = {key:('' if values.get(key) is None else str(values.get(key,''))).strip() for key in BY_KEY}
    if extras:
        return {'status':'validation_error','raw':raw,'errors':['本问卷只接收附件中的12项字段，请重新填写本版问卷。']}
    qc = normalize({'form_content':json.dumps(raw,ensure_ascii=False,allow_nan=False)})
    if qc.get('qc_pass') is not True:
        return {'status':'validation_error','raw':raw,'errors':[qc.get('error_message') or '请核对填写信息。'],'qc':qc}
    eligibility=applicable({'patient_data':qc['patient_data']})
    if eligibility.get('model_applicable') is not True:
        return {'status':'not_applicable','raw':raw,'errors':[eligibility.get('inapplicable_message') or '输入条件未满足。'],'qc':qc}
    return {'status':'ready','raw':raw,'errors':[],'qc':qc}
