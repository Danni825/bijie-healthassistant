import json
import math
FEATURES = ['age', 'gender', 'height', 'weight', 'smoking', 'diabetes', 'htn', 'hld', 'drinking', 'exercise', 'sleep', 'chestpain']
ENUMS = {'gender': [1, 2], 'smoking': [1, 2, 3], 'diabetes': [0, 1], 'htn': [0, 1], 'hld': [0, 1], 'drinking': [1, 2, 3], 'exercise': [0, 1], 'sleep': [1, 2, 3], 'chestpain': [0, 1]}
def _validate(payload):
    if not isinstance(payload, dict):
        raise ValueError("输入需为12字段对象")
    missing = [c for c in FEATURES if c not in payload or payload[c] is None]
    if missing:
        raise ValueError("需补充必填字段；未知病史不能当作无："+",".join(missing))
    extra = sorted(set(payload)-set(FEATURES))
    if extra:
        raise ValueError("不支持额外字段；胸痛只收是/否："+",".join(extra))
    clean = {}
    bounds = {"age": [40, 110], "height": [100, 230], "weight": [25, 250]}
    for field in FEATURES:
        value = payload[field]
        if isinstance(value, bool) and field in bounds:
            raise ValueError(field+"需填写数值")
        try:
            value = float(value)
        except (ValueError, TypeError):
            raise ValueError(field+"需按字段说明填写数值编码")
        if not math.isfinite(value):
            raise ValueError(field+"需为有限数值")
        if field in ENUMS:
            if value not in ENUMS[field]:
                raise ValueError(field+"允许编码为"+str(ENUMS[field]))
            clean[field] = int(value)
        else:
            lo, hi = bounds[field]
            if not lo <= value <= hi:
                raise ValueError(field+"超出工具取值范围")
            if field == "age" and value != int(value):
                raise ValueError("年龄需为整数")
            clean[field] = value
    return clean

def main(params):
    try:
        _validate(params.get('patient_data') or {})
        return {'model_applicable': True, 'inapplicable_message': ''}
    except (ValueError, TypeError, KeyError) as exc:
        return {'model_applicable': False, 'inapplicable_message': str(exc)}
