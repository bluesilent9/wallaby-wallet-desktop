"""Account login secrets in KDE Wallet; never in the public broker or config files."""
import hashlib,json,re
APP='Wallaby Wallet'
FOLDER='Wallaby Wallet Desktop'

def endpoint(config):
    fields=[config.get(key,'') for key in ('hostname','ssh_user','ssh_port','identity_file')]
    return hashlib.sha256(json.dumps(fields,separators=(',',':')).encode()).hexdigest()

class Credentials:
    def __init__(self,config):self.key=endpoint(config)
    def operation(self,action,value=None):
        import dbus
        bus=None;wallet=None;handle=-1
        try:
            bus=dbus.SessionBus(private=True)
            wallet=dbus.Interface(bus.get_object('org.kde.kwalletd6','/modules/kwalletd6'),'org.kde.KWallet')
            name=wallet.localWallet(timeout=10)
            # Looking up a nonexistent entry must not cause an unlock prompt.
            if action in ('read','delete') and wallet.keyDoesNotExist(name,FOLDER,self.key,timeout=10):return None
            handle=int(wallet.open(name,dbus.Int64(0),APP,timeout=120))
            if handle<0:raise ValueError('KDE Wallet was not unlocked.')
            if action=='read':
                raw=str(wallet.readPassword(handle,FOLDER,self.key,APP,timeout=10))
                if not raw:return None
                row=json.loads(raw)
                if not isinstance(row,dict) or set(row)!={'server_id','user_id','password'} or not re.fullmatch('[0-9a-f]{64}',str(row['server_id'])) or not re.fullmatch('[0-9a-f]{32}',str(row['user_id'])) or not isinstance(row['password'],str) or not 1<=len(row['password'])<=1024:raise ValueError('Invalid saved credential.')
                return row
            if action=='write':
                if not wallet.hasFolder(handle,FOLDER,APP,timeout=10) and not wallet.createFolder(handle,FOLDER,APP,timeout=10):raise ValueError('KDE Wallet folder unavailable.')
                if int(wallet.writePassword(handle,FOLDER,self.key,json.dumps(value,ensure_ascii=True),APP,timeout=10))!=0:raise ValueError('KDE Wallet could not save the login.')
            elif action=='delete':
                if wallet.hasEntry(handle,FOLDER,self.key,APP,timeout=10) and int(wallet.removeEntry(handle,FOLDER,self.key,APP,timeout=10))!=0:raise ValueError('KDE Wallet could not remove the login.')
            else:raise ValueError('Invalid credential action.')
        except (dbus.DBusException,OSError,ValueError,TypeError,KeyError):
            raise ValueError('KDE Wallet could not '+{'read':'read','write':'save','delete':'delete'}.get(action,'access')+' the remembered login. Unlock KDE Wallet and try again.') from None
        finally:
            if wallet is not None and handle>=0:
                try:wallet.close(handle,False,APP,timeout=5)
                except dbus.DBusException:pass
            if bus is not None:bus.close()
    def read(self):return self.operation('read')
    def delete(self):return self.operation('delete')
    def save(self,server_id,user_id,password):
        if not re.fullmatch('[0-9a-f]{64}',str(server_id)) or not re.fullmatch('[0-9a-f]{32}',str(user_id)) or not isinstance(password,str) or not 1<=len(password)<=1024:raise ValueError('Invalid remembered login.')
        return self.operation('write',{'server_id':server_id,'user_id':user_id,'password':password})
