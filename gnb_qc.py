import json
import math
FEATURES = ['age', 'gender', 'height', 'weight', 'smoking', 'diabetes', 'htn', 'hld', 'drinking', 'exercise', 'sleep', 'chestpain']
ENUMS = {'gender': [1, 2], 'smoking': [1, 2, 3], 'diabetes': [0, 1], 'htn': [0, 1], 'hld': [0, 1], 'drinking': [1, 2, 3], 'exercise': [0, 1], 'sleep': [1, 2, 3], 'chestpain': [0, 1]}
LABELS = {'age': '年龄（岁）', 'gender': '性别', 'height': '身高（cm）', 'weight': '体重（kg）', 'smoking': '吸烟情况', 'diabetes': '是否有糖尿病或血糖升高的情况？', 'htn': '是否有高血压病史？', 'hld': '是否有血脂异常病史？', 'drinking': '饮酒情况', 'exercise': '是否定期锻炼？', 'sleep': '通常每天的睡眠时长', 'chestpain': '既往是否有过胸痛？'}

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

def _unwrap(value):
    if isinstance(value, dict):
        for key in ('value', 'selected', 'text', 'answer'):
            if key in value:
                return _unwrap(value[key])
    return value

def _extract(obj):
    if isinstance(obj, dict):
        direct = {key: _unwrap(obj[key]) for key in FEATURES if key in obj}
        if direct:
            return direct
        key = obj.get('key') or obj.get('name') or {v:k for k,v in LABELS.items()}.get(obj.get('label'))
        if key in FEATURES:
            for candidate in ('value', 'selected', 'text', 'answer'):
                if candidate in obj:
                    return {key: _unwrap(obj[candidate])}
        merged = {}
        for value in obj.values():
            result = _extract(value)
            for key, value in result.items():
                if key in merged and merged[key] != value:
                    raise ValueError('表单同一字段存在冲突：'+LABELS.get(key,key))
                merged[key] = value
        return merged
    if isinstance(obj, list):
        merged = {}
        for item in obj:
            for key, value in _extract(item).items():
                if key in merged and merged[key] != value:
                    raise ValueError('表单同一字段存在冲突：'+LABELS.get(key,key))
                merged[key] = value
        return merged
    return {}

def main(params):
    try:
        content = params.get('form_content', '')
        payload = json.loads(content) if isinstance(content, str) else content
        raw = _extract(payload)
        missing = [LABELS[k] for k in FEATURES if k not in raw or raw[k] is None or raw[k] == '' or raw[k] == '请选择']
        if missing:
            raise ValueError('请填写或选择：'+'、'.join(missing)+'。未知情况请先核实，不能当作否。')
        clean = _validate(raw)
        return {'qc_pass': True, 'error_message': '', 'patient_data': clean,
                'model_input_json': json.dumps(clean, ensure_ascii=False, allow_nan=False)}
    except (ValueError, TypeError, KeyError, RecursionError) as exc:
        return {'qc_pass': False, 'error_message': str(exc), 'patient_data': {}, 'model_input_json': ''}
