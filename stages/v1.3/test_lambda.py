#!/usr/bin/env python3
"""Offline Alexa regression tests for stage 5B + generic host inventory."""
import importlib.util, io, json, os, sys, types
from unittest.mock import patch
os.environ['HERMES_URL']='https://alexa.example.test/v1/chat/completions'
os.environ['NEXUS_JOBS_URL']='https://nexus-jobs.example.test'
DATA={}
class Table:
    def get_item(self,Key):return {'Item':DATA[Key['userId']]} if Key['userId'] in DATA else {}
    def put_item(self,Item):DATA[Item['userId']]=Item
    def delete_item(self,Key):DATA.pop(Key['userId'],None)
class Res:
    def Table(self,_):return Table()
class Secrets:
    def get_secret_value(self,SecretId):
        return {'SecretString':json.dumps({
            'HERMES_API_KEY':'dummy', 'CF_ACCESS_CLIENT_ID':'dummy',
            'CF_ACCESS_CLIENT_SECRET':'dummy', 'NEXUS_EDGE_TOKEN':'dummy',
            'NEXUS_CF_ACCESS_CLIENT_ID':'dummy','NEXUS_CF_ACCESS_CLIENT_SECRET':'dummy',
        })}
sys.modules['boto3']=types.SimpleNamespace(client=lambda _:Secrets(),resource=lambda _:Res())
spec=importlib.util.spec_from_file_location('nexus_lambda',os.path.join(os.path.dirname(__file__),'lambda_function.py'))
lam=importlib.util.module_from_spec(spec);spec.loader.exec_module(lam)
class Response:
    def __init__(self,obj):self.raw=json.dumps(obj).encode()
    def __enter__(self):return self
    def __exit__(self,*args):return False
    def read(self,n=-1):return self.raw[:n]
last_job='0123456789abcdef0123456789abcdef'
job_type={'tool':'nexus.health_summary'}
state={'state':'queued'}
def urlopen(req,timeout=0):
    assert req.full_url.startswith(('https://nexus-jobs.example.test/','https://alexa.example.test/'))
    if req.full_url.endswith('/v1/jobs'):
        job_type['tool']=json.loads(req.data)['tool']
        assert job_type['tool'] in ('nexus.health_summary','homelab.summary')
        return Response({'ok':True,'job_id':last_job,'state':'queued'})
    if req.full_url.endswith('/'+last_job):
        result=({'hosts':[
             {'name':'controller','label':'Main Server','reachability':'online','checks':{}},
             {'name':'gpu-node','label':'GPU Server','reachability':'online','checks':{}},
             {'name':'apps-node','label':'App Server','reachability':'not_configured'},
             {'name':'cluster-node','label':'Cluster Server','reachability':'unavailable'},
        ]} if job_type['tool']=='homelab.summary' else
        {'services':[{'service':'hermes-gateway.service','status':'active'},
                     {'service':'hermes-alexa.service','status':'active'}]})
        return Response({'ok':True,'job':{'state':state['state'],'tool':job_type['tool'],'result':result}})
    if req.full_url.endswith('/v1/chat/completions'):
        return Response({'choices':[{'message':{'content':'Conversational reply'}}]})
    raise AssertionError(req.full_url)
def ask(intent):
    event={'session':{'user':{'userId':'same-user'}},'request':{'type':'IntentRequest','intent':{'name':intent}}}
    return lam.lambda_handler(event,None)['response']['outputSpeech']['ssml']
with patch.object(lam.urllib.request,'urlopen',side_effect=urlopen):
    assert 'Nexus online' in lam.handle_launch({'session':{'user':{'userId':'same-user'}}})['response']['outputSpeech']['ssml']
    print('PASS Nexus greeting')
    assert 'started checking the Hermes gateway' in ask('StartHealthJobIntent')
    state['state']='completed'
    assert 'both running' in ask('CheckJobIntent')
    print('PASS original two-service Alexa health check')
    assert 'started checking your configured servers' in ask('StartHomelabJobIntent')
    state['state']='queued'
    assert 'still running' in ask('CheckJobIntent')
    state['state']='completed'
    result=ask('CheckJobIntent')
    assert 'Main Server' in result and 'GPU Server' in result and 'could not be checked' in result, result
    print('PASS config-driven host summary and safe partial-status reporting')
    lam.NEXUS_JOBS_URL='http://insecure.example.test'
    assert "couldn&#x27;t start" in ask('StartHomelabJobIntent')
    print('PASS insecure job endpoint rejected')
print('LAMBDA_V12_OK')
