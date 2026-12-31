"""Loopback fallback for clients without refreshed EvalDesk MCP tools."""
import http.client
import json
import os
import sys


def call(data):
    # Use a literal loopback address, no proxies, redirects, or provider credentials.
    port = int(os.environ.get('EVALDESK_PORT','18767'))
    connection = http.client.HTTPConnection('127.0.0.1',port,timeout=12)

    def local(path,value=None):
        body = json.dumps(value,ensure_ascii=False).encode() if value else None
        connection.request('POST' if body else 'GET','/api/'+path,body=body,headers={
            'X-EvalDesk':'1','Content-Type':'application/json','Origin':'http://127.0.0.1:'+str(port)})
        response = connection.getresponse()
        result = json.loads(response.read())
        if response.status!=200:
            raise ValueError(result.get('error','Request rejected.'))
        return result

    try:
        if local('health').get('service')!='evaldesk-community-1':
            raise ValueError('Wrong EvalDesk workspace.')
        if data['cmd']=='skills':
            return [{k:item[k] for k in ('name','title','source')} for item in local('library')['skills']]
        if data['cmd'] not in ('chat','find'):
            raise ValueError('Choose skills, find or chat.')
        return local('regressions',data)
    finally:
        connection.close()


if __name__=='__main__':
    try:
        result=call(json.loads(sys.stdin.buffer.read(256001)))
        sys.stdout.buffer.write(json.dumps(result,ensure_ascii=False).encode()+b'\n')
    except (ValueError,KeyError,TypeError,AttributeError) as error:
        sys.exit(str(error))
    except (OSError,http.client.HTTPException):
        sys.exit('Open EvalDesk on this computer and retry.')
