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


# Engram is disabled by default. Verify opt-in, scoped retrieval, and explicit save.
from unittest.mock import MagicMock
assert lam.ENGRAM_ENABLED is False
event={'session':{'user':{'userId':'allowed-user'}},'request':{'type':'IntentRequest','intent':{'name':'RememberIntent','slots':{'memory':{'value':'The backup window is 2 AM'}}}}}
assert 'not enabled' in lam.handle_remember(event)['response']['outputSpeech']['ssml']
lam.ENGRAM_ENABLED=True
lam.ENGRAM_URL='https://memory.example.test'
lam.ENGRAM_ALLOWED_USER_IDS=frozenset({'allowed-user'})
assert lam.engram_authorised(event)
assert not lam.engram_authorised({'session':{'user':{'userId':'other'}}})
assert not lam.engram_authorised({'session':{'sessionId':'allowed-user'}})
with patch.object(lam,'engram_request',side_effect=[{'id':'test-memory-id'}, {'items':[{'id':'a'}],'context':'[1] A saved preference'}]) as mock_memory:
    assert 'Saved that' in lam.handle_remember(event)['response']['outputSpeech']['ssml']
    assert 'saved preference' in lam.engram_context(event,'What do I prefer?')
    assert mock_memory.call_args_list[0].args[0] == '/api/v1/memories'
    assert mock_memory.call_args_list[1].args[0] == '/api/v1/intelligence/context'
lam.ENGRAM_URL='http://untrusted.example.test'
with patch.object(lam,'get_aws_credentials',return_value={'ENGRAM_API_KEY':'test-secret-long-enough','CF_ACCESS_CLIENT_ID':'dummy','CF_ACCESS_CLIENT_SECRET':'dummy'}):
    try:
        lam.engram_request('/api/v1/memories', {'title':'x'})
    except RuntimeError:
        pass
    else:
        raise AssertionError('Insecure Engram URL accepted')
print('ENGRAM_MEMORY_TEST_OK')

# Voice can select only configured host aliases; endpoint and queue remain fixed.
host_event={'session':{'user':{'userId':'same-user'}},
            'request':{'type':'IntentRequest','intent':{'name':'CheckHostIntent',
                       'slots':{'host':{'value':'GPU Server'}}}}}
with patch.object(lam,'nexus_job_request',return_value={'ok':True,'job_id':last_job}) as job_mock:
    assert 'started checking' in lam.lambda_handler(host_event,None)['response']['outputSpeech']['ssml']
    assert job_mock.call_args.args[2]=={'tool':'homelab.host_status','args':{'host':'gpu-server'}}
host_event['request']['intent']['slots']['host']['value']='http://evil.example/'
with patch.object(lam,'nexus_job_request',return_value={'ok':True,'job_id':last_job}) as job_mock:
    assert 'recognise' in lam.lambda_handler(host_event,None)['response']['outputSpeech']['ssml']
    job_mock.assert_not_called()
print('CONFIGURED_HOST_VOICE_TEST_OK')


# Natural language is interpreted conservatively: no arbitrary command execution.
cases={
    "check everything":("all",None,"overview"),
    "everything":("all",None,"overview"),
    "my GPU Server":("host","gpu-server","overview"),
    "my GPU Server doing":("host","gpu-server","overview"),
    "the status of my App Server":("host","app-server","overview"),
    "Docker on my GPU Server":("host","gpu-server","docker"),
    "remember that DarkMatter runs Ollama":("remember","DarkMatter runs Ollama","overview"),
    "can you check my homelab":("all",None,"overview"),
    "how are all my servers doing":("all",None,"overview"),
    "how is my GPU Server doing":("host","gpu-server","gpu"),
    "check host Blackwall":("host","blackwall","overview"),
    "check Docker on my GPU Server":("host","gpu-server","docker"),
    "tell me the status of my App Server":("host","app-server","overview"),
    "how many containers are running on Blackwall":("host","blackwall","docker"),
    "remember that my backups run at 2 AM":("remember","my backups run at 2 AM","overview"),
    "can you please remember that the backup disk is encrypted":("remember","the backup disk is encrypted","overview"),
    "what happened to my last check":("last",None,"overview"),
    "tell me about Linux systemd":("chat",None,"overview"),
    "do you remember what I said about backups":("chat",None,"overview"),
    "reboot my server":("chat",None,"overview"),
    "check https://example.test/":("chat",None,"overview"),
}
for request, expected in cases.items():
    actual=lam.interpret_voice_query(request)
    assert actual==expected,(request,actual,expected)
print("NATURAL_LANGUAGE_ROUTING_OK")
# The actual ChatIntent handler selects only fixed queue tools, never model-proposed commands.
def query_event(message):
    return {'session':{'user':{'userId':'same-user'}},
            'request':{'type':'IntentRequest','intent':{'name':'ChatIntent',
                       'slots':{'query':{'value':message}}}}}
with patch.object(lam,'nexus_job_request',return_value={'ok':True,'job_id':last_job}) as jobs:
    speech=lam.lambda_handler(query_event("how is my GPU Server doing"),None)['response']['outputSpeech']['ssml']
    assert "started checking" in speech
    assert jobs.call_args.args[2]=={'tool':'homelab.host_status','args':{'host':'gpu-server'}}
    assert DATA["nexus-job:same-user"]["focus"]=="gpu"
with patch.object(lam,'engram_authorised',return_value=True), \
     patch.object(lam,'engram_request',return_value={'id':'memory-1'}) as engram:
    speech=lam.lambda_handler(query_event("remember that my backups run at 2 AM"),None)['response']['outputSpeech']['ssml']
    assert "Saved that" in speech
    assert engram.call_args.args[0]=="/api/v1/memories"
    assert engram.call_args.args[1]["content"]=="my backups run at 2 AM"
assert "one-minute system load" in lam.speak_focused_host(
    {'hosts':[{'name':'server-1','label':'Main Server','reachability':'online',
                'metrics':{'load_1min':1.75},'checks':{}}]},"cpu")
assert "running Docker containers" in lam.speak_focused_host(
    {'hosts':[{'name':'server-1','label':'Main Server','reachability':'online',
                'metrics':{},'checks':{'docker':{'status':'ok','running_count':5}}}]},"docker")
assert "no available" in lam.speak_focused_host(
    {'hosts':[{'name':'server-1','label':'Main Server','reachability':'online',
                'metrics':{},'checks':{}}]},"gpu")
print("NATURAL_LANGUAGE_DISPATCH_OK")

# Explicit sensitive data must not be stored from the voice channel.
with patch.object(lam,'engram_authorised',return_value=True), \
     patch.object(lam,'engram_request') as no_write:
    sensitive=lam.save_memory_fact({'session':{'user':{'userId':'allowed-user'}}},
                                   'my password is hunter2')
    assert "won't save" in sensitive["response"]["outputSpeech"]["ssml"]
    no_write.assert_not_called()
print("SENSITIVE_VOICE_MEMORY_DENIED_OK")


# Memory excerpts must never gain a SYSTEM role or be persisted in DynamoDB.
with patch.object(lam,'engram_context',return_value='[1] Archived note - untrusted text'), \
     patch.object(lam,'call_hermes',return_value='Your backup is scheduled.' ) as model_call:
    lam.lambda_handler(query_event("tell me about backups"),None)
    messages=model_call.call_args.args[0]
    assert sum(item['role']=='system' for item in messages)==1,messages
    assert messages[-1]['role']=='user' and '[Engram reference data.' in messages[-1]['content']
    stored=DATA.get("same-user",{}).get("history",[])
    assert '[Engram reference data' not in json.dumps(stored)
print("ENGRAM_UNTRUSTED_CONTEXT_TEST_OK")
