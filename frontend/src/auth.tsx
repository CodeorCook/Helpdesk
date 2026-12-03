import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from 'react';
import { api, ApiError, signIn, signOut, clearSessionState, type Session, type User } from './api';
type Auth = { user: User | null; loading: boolean; error: string; passwordChanged: boolean; refresh: (silent?:boolean) => Promise<void>; login: (email:string,password:string) => Promise<User>; logout: () => Promise<void>; forgetSession: (changed?:boolean) => void };
const Context = createContext<Auth | null>(null);
export function AuthProvider({children}: {children: ReactNode}) {
  const [user,setUser] = useState<User | null>(null);
  const [loading,setLoading] = useState(true);
  const [error,setError] = useState('');
  const [passwordChanged,setPasswordChanged] = useState(false);
  const sessionGeneration = useRef(0);
  async function refresh(silent=false) {
    const generation=sessionGeneration.current;
    if(!silent) setLoading(true); setError('');
    try { const session=await api<Session>('/auth/me'); if(generation===sessionGeneration.current)setUser(session.user); }
    catch(e) { if(generation===sessionGeneration.current){setUser(null); if (!(e instanceof ApiError && e.status === 401)) setError((e as Error).message);} }
    finally { if(!silent&&generation===sessionGeneration.current) setLoading(false); }
  }
  useEffect(() => { void refresh(); }, []);
  async function login(email:string,password:string) { const next=await signIn(email,password); sessionGeneration.current++; setLoading(false); setUser(next); setPasswordChanged(false); setError(''); return next; }
  async function logout() {
    try { await signOut(); } catch(e) { if (!(e instanceof ApiError && e.status === 401)) throw e; }
    sessionGeneration.current++;setUser(null);
  }
  function forgetSession(changed=false) { sessionGeneration.current++; clearSessionState(); setLoading(false); setPasswordChanged(changed); setUser(null); setError(''); }
  return <Context.Provider value={{user,loading,error,passwordChanged,refresh,login,logout,forgetSession}}>{children}</Context.Provider>;
}
export function useAuth() { const context=useContext(Context); if(!context) throw new Error('AuthProvider required'); return context; }
