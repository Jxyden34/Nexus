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
            'ENGRAM_API_KEY':'engram-read-demo', 'ENGRAM_WRITE_API_KEY':'engram-write-demo',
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
    assert req.full_url.startswith(('https://nexus-jobs.example.test/','https://alexa.example.test/','https://engram.example.test/'))
    if req.full_url.endswith('/v1/jobs'):
        data=json.loads(req.data)
        job_type['tool']=data['tool']
        job_type['args']=data['args']
        assert job_type['tool'] in ('nexus.health_summary','homelab.summary','homelab.query')
        return Response({'ok':True,'job_id':last_job,'state':'queued'})
    if req.full_url.endswith('/'+last_job):
        result=({'status':'ok','host':'darkmatter','summary':'DarkMatter is responding. GPU data: RTX 3060.'}
        if job_type['tool']=='homelab.query' else {'hosts':[
             {'name':'controller','label':'Main Server','reachability':'online','checks':{}},
             {'name':'gpu-node','label':'GPU Server','reachability':'online','checks':{}},
             {'name':'apps-node','label':'App Server','reachability':'not_configured'},
             {'name':'cluster-node','label':'Cluster Server','reachability':'unavailable'},
        ]} if job_type['tool']=='homelab.summary' else
        {'services':[{'service':'hermes-gateway.service','status':'active'},
                     {'service':'hermes-alexa.service','status':'active'}]})
        return Response({'ok':True,'job':{'state':state['state'],'tool':job_type['tool'],'result':result}})
    if req.full_url.endswith('/api/v1/search'):
        assert req.get_header('Authorization')=='Bearer engram-read-demo'
        return Response([{'title':'Home preferences','content':'The owner prefers local processing.'}])
    if req.full_url.endswith('/api/v1/memories'):
        assert req.get_header('Authorization')=='Bearer engram-write-demo'
        assert json.loads(req.data)['content']=='I prefer local models'
        return Response({'id':'00000000-0000-4000-8000-000000000001'})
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

    # The new voice route stays separate from generic chat and does not accept arbitrary tools.
    lam.NEXUS_HOST_ALIASES=('darkmatter','blackwall')
    def ask_query(q):
        event={'session':{'user':{'userId':'same-user'}},'request':{
            'type':'IntentRequest','intent':{'name':'ChatIntent','slots':{'query':{'value':q}}}}}
        return lam.lambda_handler(event,None)['response']['outputSpeech']['ssml']

    assert 'check that now' in ask_query("How's DarkMatter doing?")
    assert job_type['tool']=='homelab.query' and job_type['args']['query']=="How's DarkMatter doing?"
    assert 'GPU data: RTX 3060' in ask('CheckJobIntent')
    assert 'check that now' in ask_query('What about its GPUs?')
    assert job_type['args']['context']=="How's DarkMatter doing?"
    assert 'check that now' in ask_query('its GPUs')
    assert job_type['args']['context']=="How's DarkMatter doing?"
    assert 'GPU data: RTX 3060' in ask('CheckJobIntent')
    print('PASS read-only named-host and contextual follow-up questions')

    lam.ENGRAM_URL='https://engram.example.test'
    lam.ENGRAM_PROJECT_ID='00000000-0000-4000-8000-000000000001'
    assert 'Conversational reply' in ask_query('Tell me what Docker is')
    remember_event={'session':{'user':{'userId':'same-user'}},'request':{
        'type':'IntentRequest','intent':{'name':'RememberFactIntent',
        'slots':{'fact':{'value':'I prefer local models'}}}}}
    assert 'Saved that to Engram' in lam.lambda_handler(remember_event,None)['response']['outputSpeech']['ssml']
    assert 'Manage or delete' in ask_query('Forget memory')
    print('PASS Engram read-only recall, explicit write and deletion guard')

    lam.NEXUS_JOBS_URL='http://insecure.example.test'
    assert "couldn&#x27;t start" in ask('StartHomelabJobIntent')
    print('PASS insecure job endpoint rejected')
print('LAMBDA_V12_OK')
