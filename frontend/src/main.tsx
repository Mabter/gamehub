import React,{useEffect,useState} from "react"
import {createRoot} from "react-dom/client"
import "./style.css"

type Named={id:number,name:string}
type Access={staff:boolean,owner:boolean,rights:string[],blocked?:Named[]}
type Game={genreId:number,id:number,title:string,cover:string,date:string,genre:string,score:number,votes:number,price:string,description:string,status:string,favorite:boolean}
type Review={id:number,author:string,text:string,date:string,mine:boolean,rating:number,game:number}
type Person={id:number,name:string,friend:boolean,following:boolean,unread:boolean}
type Msg={id:number,mine:boolean,text:string}
const pages=["Обзор","Каталог","Библиотека","Избранное","Сообщество","Профиль"]
const icons=["M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z","M4 5h16M4 12h16M4 19h16","M4 4v16M9 4v16M14 5l6 14","M12 21L3 12C-2 4 7 0 12 7C17 0 26 4 21 12Z","M2 21v-2a7 7 0 0114 0v2M9 3a4 4 0 100 8a4 4 0 100-8M17 4q6 4 0 7M18 14q4 1 4 7","M4 21a8 8 0 0116 0M12 3a4 4 0 100 8a4 4 0 100-8"]
function Icon({i}:{i:number}){return <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d={icons[i]}/></svg>}
async function api(url:string,data?:Record<string,string>|FormData){
 const token=document.cookie.split("; ").find(x=>x.startsWith("csrftoken="))?.slice(10)||""
 const r=await fetch("/api/"+url+"/",data?{method:"POST",headers:{"X-CSRFToken":token},body:data instanceof FormData?data:new URLSearchParams(data)}:{})
 const result=await r.json().catch(()=>({}))
 if(!r.ok)throw Error(result.error||"Не удалось выполнить запрос. Обновите страницу.")
 return result
}
function App(){
 const [access,setAccess]=useState<Access>({owner:false,staff:false,rights:[]})
 const [genres,setGenres]=useState<Named[]>([])
 const [editor,setEditor]=useState<Game|"add"|null>(null)
 const can=(right:string)=>access.rights.includes(right)
 const admin=access.owner||access.staff||access.rights.length>0
 const [email,setEmail]=useState("")
 const [games,setGames]=useState<Game[]>([]),[user,U]=useState("")
 const [page,P]=useState(0),[hero,H]=useState(0),[query,Q]=useState(""),[genre,G]=useState(""),[sort,T]=useState("rating")
 const [id,I]=useState(0),[auth,A]=useState(""),[error,E]=useState(""),[reviews,R]=useState<Review[]>([])
 const [people,B]=useState<Person[]>([]),[feed,F]=useState<Review[]>([]),[chat,C]=useState(0),[msgs,M]=useState<Msg[]>([])
 const fail=(e:Error)=>E(e.message)
 async function load(){
  const data=await api("catalog")
  setEmail(data.email||"");setGames(data.games);U(data.user);setAccess(data.access);setGenres(data.genres)
 }
 useEffect(()=>{load().catch(fail)},[])
 useEffect(()=>{
  if(!id)return
  let active=true
  api("game/"+id+"/reviews").then(d=>{if(active)R(d.reviews)}).catch(fail)
  return ()=>{active=false}
 },[id])
 async function social(current=()=>true){
  const data=await api("community")
  if(current()){B(data.people);F(data.feed);setAccess(data.access)}
 }
 useEffect(()=>{
  if(!user){B([]);F([]);return}
  let active=true
  async function poll(){
   if(document.hidden)return
   try{
    await social(()=>active)
    if(chat){const d=await api("contact/"+chat,{action:"read"});if(active)M(d.messages)}
   }catch(e){
    if(active)try{
     const latest=await api("catalog")
     if(active&&!latest.user){go(0);U("");setAccess(latest.access);setGames(latest.games);setEmail("");return}
     if(active)fail(e as Error)
    }catch{if(active)fail(e as Error)}
   }
  }
  poll();const timer=setInterval(poll,7000)
  return ()=>{active=false;clearInterval(timer)}
 },[user,chat])
 const [member,setMember]=useState(0)
 useEffect(()=>{
  if(page===6&&!admin)go(0)
  if(editor&&!can(editor==="add"?"add_game":"change_game"))setEditor(null)
 },[access,page,editor])
 function close(){setEditor(null);setMember(0);A("");I(0);C(0);M([]);R([]);E("")}
 useEffect(()=>{const esc=(e:KeyboardEvent)=>{if(e.key==="Escape")close()};window.addEventListener("keydown",esc);return ()=>window.removeEventListener("keydown",esc)},[])
 function go(n:number){close();if(n>1&&!user){A("login");return}P(n);Q("");G("")}
 async function entry(g:Game,status:string,favorite:boolean){
  if(!user)return A("login")
  await api("game/"+g.id+"/entry",{status,favorite:favorite?"on":""});await load()
 }
 const list=games.filter(g=>(page!==2||g.status)&&(page!==3||g.favorite)&&(!genre||genre===g.genre)&&g.title.toLowerCase().includes(query.toLowerCase().trim()))
 .sort((a,b)=>sort==="rating"?b.score-a.score:sort==="price"?+a.price-+b.price:a.title.localeCompare(b.title))
 const featured=[...games].sort((a,b)=>b.votes-a.votes||a.id-b.id)
 const h=featured[hero]??featured[0],g=games.find(x=>x.id===id)
 const count=featured.length
 const index=featured.indexOf(h)
 const slides=count>1?[featured[count-1],...featured,featured[0]]:featured
 const [target,setTarget]=useState<number|null>(null)
 const [dragging,setDragging]=useState(false)
 const drag=React.useRef<{id:number,x:number,y:number,time:number}|null>(null)
 const moving=target!==null
 function settle(){
  if(target!==null&&count)H((target+count)%count)
  setTarget(null)
 }
 useEffect(()=>{
  if(!moving)return
  const fallback=window.setTimeout(settle,750)
  return ()=>window.clearTimeout(fallback)
 },[target,count])
 function startDrag(e:React.PointerEvent<HTMLElement>){
  if(moving||!e.isPrimary||e.button!==0||count<2||drag.current||(e.target as Element).closest("button,.controls"))return
  e.currentTarget.setPointerCapture(e.pointerId)
  e.currentTarget.style.removeProperty("--pull")
  drag.current={id:e.pointerId,x:e.clientX,y:e.clientY,time:e.timeStamp}
  setDragging(true)
 }
 function moveDrag(e:React.PointerEvent<HTMLElement>){
  const start=drag.current
  if(!start||start.id!==e.pointerId)return
  const width=e.currentTarget.clientWidth
  const dx=Math.max(-width,Math.min(width,e.clientX-start.x))
  e.currentTarget.style.setProperty("--pull",dx+"px")
 }
 function endDrag(e:React.PointerEvent<HTMLElement>){
  const start=drag.current
  if(!start||start.id!==e.pointerId)return
  drag.current=null
  const dx=e.clientX-start.x
  const flick=Math.abs(dx)>24&&Math.abs(dx)/(e.timeStamp-start.time)>.5
  const change=e.type==="pointerup"&&Math.abs(dx)>Math.abs(e.clientY-start.y)
   &&(flick||Math.abs(dx)>Math.min(110,e.currentTarget.clientWidth*.18))
  setDragging(false)
  setTarget(change?index+(dx<0?1:-1):index)
 }
 const [hidden,setHidden]=useState(document.hidden)
 useEffect(()=>{
  const visibility=()=>setHidden(document.hidden)
  document.addEventListener("visibilitychange",visibility)
  return ()=>document.removeEventListener("visibilitychange",visibility)
 },[])
 const rotating=page===0 && featured.length>1 && !moving && !dragging && !hidden && !auth && !id && !chat && !member && !editor
 useEffect(()=>{
  if(!rotating)return
  const timer=window.setTimeout(()=>setTarget(index+1),6000)
  return ()=>window.clearTimeout(timer)
 },[rotating,index,count])
 useEffect(()=>{if(page!==0){drag.current=null;setDragging(false);setTarget(null)}},[page])
 const done=games.filter(x=>x.status==="done").length
 const personal=feed.filter(x=>x.author===user)
 const xp=done*100+games.filter(x=>x.status).length*10+personal.length*20
 function favorite(x:Game){return <button aria-label={x.favorite?"Убрать из избранного":"В избранное"} className={"heart "+(x.favorite?"liked":"")} onClick={()=>entry(x,x.status,!x.favorite).catch(fail)}><Icon i={3}/></button>}
 function form(e:React.FormEvent<HTMLFormElement>,submit:(data:Record<string,string>)=>Promise<void>){
  e.preventDefault();E("");const el=e.currentTarget
  submit(Object.fromEntries(new FormData(el)) as Record<string,string>).then(()=>el.reset()).catch(fail)
 }
 async function removeGame(x:Game){
  if(!window.confirm("Удалить «"+x.title+"»? Все отзывы и записи об этой игре в библиотеках и избранном тоже удалятся. Отменить это действие нельзя."))return
  try{
   await api("manage/game/"+x.id+"/delete",{confirm:String(x.id)})
   close();H(0);setTarget(null);G("");await load();await social()
  }catch(e){fail(e as Error)}
 }
 function actions(x:Game){
  if(!can("change_game")&&!can("delete_game"))return null
  return <div className="gameTools">
  {can("change_game")&&<button onClick={()=>setEditor(x)}>Изменить</button>}
  {can("delete_game")&&<button className="danger" onClick={()=>removeGame(x)}>Удалить игру</button>}
  </div>
 }
 async function removeReview(r:Review){
  if(!window.confirm("Удалить отзыв пользователя "+r.author+"?"))return
  try{
   await api("game/"+r.game+"/remove",{id:String(r.id)})
   R(prev=>prev.filter(item=>item.id!==r.id));await load();await social()
  }catch(e){fail(e as Error)}
 }
 const addButton=can("add_game")&&<button className="primary" onClick={()=>setEditor("add")}>+ Добавить игру</button>
 return <>
 <aside><button className="brand" onClick={()=>go(0)}><b>✦</b> Game<span>Hub</span></button>
 <small>МЕНЮ</small>{pages.map((name,i)=><button key={name} className={page===i?"active":""} onClick={()=>go(i)}><Icon i={i}/>{name}{i===4&&people.some(p=>p.unread)&&" •"}</button>)}
 {admin&&<button className={page===6?"active":""} onClick={()=>go(6)}><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"><path d="M12 2 3 6v6q1 7 9 10 8-3 9-10V6Z M8 12l3 3 5-6"/></svg>Управление</button>}
 </aside>
 <main><header><label>⌕ <input type="search" placeholder="Найти игру…" value={query} onChange={e=>{Q(e.target.value);P(1)}}/></label>
 <button className="primary" onClick={()=>go(5)}>{user||"Войти"}</button></header>
 {page===0&&h&&<section aria-label="Игры в центре внимания" aria-roledescription="Карусель"
 className={dragging?"dragging":moving?"moving":""} onPointerDown={startDrag} onPointerMove={moveDrag}
 onPointerUp={endDrag} onPointerCancel={endDrag} onLostPointerCapture={endDrag}>
 <div className="track" style={{"--offset":(-100*((target??index)+(count>1?1:0)))+"%"} as React.CSSProperties}
 onTransitionEnd={e=>{if(e.target===e.currentTarget&&e.propertyName==="transform")settle()}}>
 {slides.map((x,i)=>{
 const active=i===index+(count>1?1:0)
 return <div key={i+"-"+x.id} className="slide" aria-hidden={!active} inert={!active}
 style={{backgroundImage:'linear-gradient(90deg,#101018f5,#10101875 56%,transparent),linear-gradient(0deg,#10101880,transparent),url("'+x.cover+'")'}}>
 <strong>В ЦЕНТРЕ ВНИМАНИЯ</strong>
 <h1>{x.title}</h1>
 <p><em>★ {x.score||"—"}</em>　{x.genre}　{x.date?.slice(0,4)}</p>
 <div className="row"><button className="primary" onClick={()=>I(x.id)}>Об игре　↗</button>{favorite(x)}</div>
 </div>})}</div>
 {count>1&&<div className="controls">
 <div className="dots">{featured.map((x,i)=><button key={x.id} aria-label={x.title} aria-current={x===h} className={x===h?"chosen":""} onClick={()=>{if(!moving&&i!==index)setTarget(i)}}/>)}</div>
 </div>}</section>}
 <div className="row"><h2>{page===0?"Лучшие по оценкам":page===6?"Управление":pages[page]}</h2>{page===1&&addButton}{page===0&&<button onClick={()=>go(1)}>Весь каталог →</button>}</div>
 {page<4&&<>
 {page>0&&<div className="row"><select value={genre} onChange={e=>G(e.target.value)}><option value="">Все жанры</option>{Array.from(new Set(games.map(x=>x.genre))).map(x=><option key={x}>{x}</option>)}</select>
 <select value={sort} onChange={e=>T(e.target.value)}><option value="rating">По рейтингу</option><option value="price">По цене</option><option value="name">По названию</option></select></div>}
 <div className="grid">{list.map(x=><article key={x.id}><button className="card" onClick={()=>I(x.id)}>
 <div className="cover" style={{backgroundImage:'url("'+x.cover+'")'}}><em>★ {x.score||"—"}</em></div>
 <div className="row"><b>{x.title}</b><span>${x.price}</span></div><p>{x.genre}　{({wish:"Хочу",playing:"Играю",done:"Пройдено"} as Record<string,string>)[x.status]}</p></button>{favorite(x)}{page===1&&actions(x)}</article>)}</div>
 {!list.length&&<p>Здесь пока нет игр. <button onClick={()=>go(1)}>Открыть каталог →</button></p>}</>}
 {page===6&&admin&&<div className="management">
 <div className="row">{addButton}{access.staff&&<a href="/admin/">Админка Django ↗</a>}</div>
 {["view_game","add_game","change_game","delete_game"].some(can)&&<>
 <h3>Игры · {games.length}</h3>
 {games.map(x=><div className="box row" key={x.id}><button onClick={()=>I(x.id)}>{x.title} ↗</button>{actions(x)}</div>)}</>}
 {can("delete_comment")&&<h3>Последние отзывы</h3>}
 {can("delete_comment")&&feed.map(r=><div className="box" key={r.id}><b>{r.author} · {games.find(x=>x.id===r.game)?.title}</b><p>{r.text}</p><button className="danger" onClick={()=>removeReview(r)}>Удалить отзыв</button></div>)}
 {can("delete_entry")&&<Records refresh={load}/>}
 {access.owner&&<><h3>Участники</h3>
 {people.map(p=><button className="person" key={p.id} onClick={()=>setMember(p.id)}>{p.name} ↗</button>)}
 {!!access.blocked?.length&&<h3>Заблокированные</h3>}
 {access.blocked?.map(p=><button className="person" key={p.id} onClick={()=>setMember(p.id)}>{p.name} ↗</button>)}</>}
 </div>}
 {page===5&&<><h2>{user} · Ур. {1+Math.floor(xp/100)}</h2><p>{xp} XP　·　Пройдено игр — {done}　·　Друзей — {people.filter(x=>x.friend).length}</p>
 <p>{done>0?"🏆 Первая победа":""} {personal.length>0?"✍ Первый отзыв":""}</p>
 {email?<p>Почта · {email}</p>:<div className="box"><p>Добавьте почту, чтобы восстановить доступ, если забудете пароль.</p><button className="primary" onClick={()=>A("bind")}>Привязать почту</button></div>}
 <button onClick={()=>api("account/logout",{}).then(()=>{go(0);return load()}).catch(fail)}>Выйти</button><h2>Мои отзывы</h2></>}
 {page===4&&<>{people.map(p=><div key={p.id} className="row box"><b><button className="person" onClick={()=>setMember(p.id)}>{p.name} ↗</button> {p.friend&&"· Друг"} {p.unread&&"• Новое сообщение"}</b>
 <button onClick={()=>api("contact/"+p.id,{action:p.following?"unfollow":"follow"}).then(()=>social()).catch(fail)}>{p.following?"Отписаться":"Подписаться"}</button>
 <button onClick={()=>C(p.id)}>Написать</button></div>)}<h2>Лента отзывов</h2></>}
 {(page===4||page===5)&&(page===5?personal:feed).map(r=><div className="box" key={r.id}><button onClick={()=>I(r.game)}>{games.find(x=>x.id===r.game)?.title} ↗</button>　{r.author}　<em>★ {r.rating}</em><p>{r.text}</p>{(r.author===user||can("delete_comment"))&&<button className="danger" onClick={()=>removeReview(r)}>Удалить отзыв</button>}</div>)}
 </main>
 {(auth||g||chat>0||member>0||editor)&&<div className="shade" onMouseDown={e=>{if(e.target===e.currentTarget)close()}}><div className="modal" role="dialog" aria-modal="true"><button className="close" aria-label="Закрыть" onClick={close}>×</button>
 {editor?<GameEditor game={editor==="add"?null:editor} genres={genres} saved={async()=>{close();G("");Q("");await load()}}/>:member?<Member changed={async()=>{close();await social()}} key={member} id={member} message={()=>{C(member);setMember(0)}}/>:auth?<Account key={auth} mode={auth} change={mode=>{E("");A(mode)}} report={E} done={async()=>{await load();close()}}/>
 :g?<><div className="cover" style={{backgroundImage:'url("'+g.cover+'")'}}/><h2>{g.title}　<em>★ {g.score||"—"}</em></h2>
 <p>{g.genre} · {g.date||"Дата неизвестна"} · ${g.price}</p><p>{g.description}</p>{actions(g)}
 <div className="row"><select aria-label="Статус игры" value={g.status} onChange={e=>entry(g,e.target.value,g.favorite).catch(fail)}><option value="">Вне библиотеки</option><option value="wish">Хочу</option><option value="playing">Играю</option><option value="done">Пройдено</option></select>{favorite(g)}</div>
 <h2>Отзывы · {reviews.length}</h2>
 {user?<form onSubmit={e=>form(e,async data=>{await api("game/"+id+"/review",data);R((await api("game/"+id+"/reviews")).reviews);await load();await social()})}>
 <textarea name="text" required maxLength={1000} placeholder="Как тебе игра?"/>
 <div className="stars" role="radiogroup" aria-label="Оценка игры">
 {[1,2,3,4,5].map(n=><label key={n} title={n+" из 5"}>
 <input type="radio" name="rating" value={n} required aria-label={n+" из 5"}/>
 <span aria-hidden="true">★</span>
 </label>)}
 </div>
 <button className="primary">Опубликовать</button></form>:<button onClick={()=>A("login")}>Войти и оставить отзыв</button>}
 {reviews.map(r=><div key={r.id} className="box">{r.author} · {r.date}　<em>★ {r.rating}</em><p>{r.text}</p>{(r.mine||can("delete_comment"))&&<button className="danger" onClick={()=>removeReview({...r,game:g.id})}>Удалить отзыв</button>}</div>)}</>
 :<><h2>{people.find(x=>x.id===chat)?.name}</h2>{msgs.map(m=><p className="box" key={m.id}>{m.mine?"Вы":"Собеседник"} · {m.text}</p>)}<form onSubmit={e=>form(e,async data=>M((await api("contact/"+chat,{...data,action:"send"})).messages))}><input name="text" required maxLength={1000} placeholder="Сообщение"/><button className="primary">Отправить</button></form></>}
 </div></div>}
 {error&&<button className="error" onClick={()=>E("")}>{error} ×</button>}
 </>
}
createRoot(document.getElementById("root")!).render(<App/>)

function Account({mode,change,report,done}:{mode:string,change:(m:string)=>void,report:(s:string)=>void,done:()=>Promise<void>}){
 const login=mode==="login", reset=mode==="reset", bind=mode==="bind"
 const [ticket,setTicket]=useState(""),[email,setEmail]=useState(""),[code,setCode]=useState("")
 const [busy,setBusy]=useState(false),[preview,setPreview]=useState(false),[success,setSuccess]=useState(false)
 const [wait,setWait]=useState(0)
 const password=React.useRef("")
 const mounted=React.useRef(true)
 useEffect(()=>()=>{mounted.current=false},[])
 useEffect(()=>{
  if(!wait)return
  const timer=setTimeout(()=>setWait(wait-1),1000)
  return ()=>clearTimeout(timer)
 },[wait])
 async function send(data:Record<string,string>,resend=false){
  if(busy)return
  setBusy(true);report("")
  try{
   if(login){
    await api("account/login",data)
    if(mounted.current)await done()
   }else if(!ticket||resend){
    if(bind&&!resend)password.current=data.password
    const reply=await api("account/"+mode,{email,password:password.current})
    if(!mounted.current)return
    setTicket(reply.ticket);setPreview(reply.preview);setWait(60);setCode("")
   }else{
    await api("account/verify",{...data,ticket,code})
    if(!mounted.current)return
    password.current=""
    if(reset)setSuccess(true)
    else await done()
   }
  }catch(err){if(mounted.current)report((err as Error).message)}
  finally{if(mounted.current)setBusy(false)}
 }
 if(success)return <div className="account"><h2>Пароль изменён</h2><button className="primary" onClick={()=>change("login")}>Войти с новым паролем</button></div>
 return <form className="account" onSubmit={e=>{e.preventDefault();send(Object.fromEntries(new FormData(e.currentTarget)) as Record<string,string>)}}>
 <h2>{login?"Вход":bind?"Привязка почты":reset?"Восстановление пароля":"Регистрация"}</h2>
 {!login&&!ticket&&<input name="email" type="email" autoComplete="email" required placeholder="Электронная почта" value={email} onChange={e=>setEmail(e.target.value)}/>}
 {bind&&!ticket&&<input name="password" type="password" required autoComplete="current-password" placeholder="Текущий пароль"/>}
 {ticket&&<>
 <p>{reset?"Если к этому адресу привязан аккаунт, код отправлен на":"Код отправлен на"} <b>{email}</b>. Действует 10 минут.</p>
 {preview&&<p className="preview">Локальный режим. Письмо выводится в терминале Django и не отправляется на почту.</p>}
 <label className="otp">
 <input aria-label="Шестизначный код" autoFocus autoComplete="one-time-code" inputMode="numeric" required pattern="[0-9]{6}" value={code} onChange={e=>setCode(e.target.value.replace(/\D/g,"").slice(0,6))}/>
 {Array.from({length:6},(_,i)=><span key={i} aria-hidden="true" className={i===code.length?"next":""}>{code[i]}</span>)}
 </label>
 <button type="button" disabled={busy||wait>0} onClick={()=>send({},true)}>{wait?"Повторный код через "+wait+" с":"Отправить код ещё раз"}</button>
 </>}
 {(login||(ticket&&mode==="register"))&&<input name="username" required autoComplete="username" placeholder="Имя пользователя"/>}
 {login&&<input name="password" type="password" required autoComplete="current-password" placeholder="Пароль"/>}
 {ticket&&!bind&&<>
 <input name={reset?"new_password1":"password1"} type="password" autoComplete="new-password" minLength={8} required placeholder={reset?"Новый пароль":"Пароль от 8 символов"}/>
 <input name={reset?"new_password2":"password2"} type="password" autoComplete="new-password" required placeholder="Повторите пароль"/>
 </>}
 <button disabled={busy} className="primary">{busy?"Подождите…":login?"Войти":!ticket?"Получить код":reset?"Изменить пароль":bind?"Подтвердить почту":"Создать аккаунт"}</button>
 {ticket&&<button type="button" onClick={()=>{setTicket("");setCode("");report("")}}>Изменить адрес</button>}
 {login&&<button type="button" onClick={()=>change("reset")}>Забыли пароль?</button>}
 {!bind&&<button type="button" onClick={()=>change(login?"register":"login")}>{login?"Зарегистрироваться":"Вернуться ко входу"}</button>}
 </form>
}

const permissionNames:Record<string,string>={
 view_game:"Просматривать игры",add_game:"Добавлять игры",change_game:"Редактировать игры",
 delete_game:"Удалять игры",delete_comment:"Удалять отзывы",delete_entry:"Удалять записи библиотек"
}
type MemberData={active:boolean,name:string,joined:string,reviews:number,manage:boolean,staff:boolean,rights:string[],inherited:string[]}
function Member({id,message,changed}:{id:number,message:()=>void,changed:()=>Promise<void>}){
 const [info,setInfo]=useState<MemberData|null>(null)
 const [notice,setNotice]=useState(""),[busy,setBusy]=useState(false)
 const path="member/"+id
 useEffect(()=>{
  let active=true
  api(path).then(data=>{if(active)setInfo(data)}).catch(e=>{if(active)setNotice(e.message)})
  return ()=>{active=false}
 },[id])
 if(!info)return <p>{notice||"Загрузка профиля…"}</p>
 function change(patch:Partial<MemberData>){setNotice("");setInfo(prev=>prev&&{...prev,...patch})}
 return <div className="member">
 <strong>ПРОФИЛЬ УЧАСТНИКА</strong>
 <h2>{info.name}</h2><p>В GameHub с {new Date(info.joined).toLocaleDateString("ru-RU")} · Отзывов — {info.reviews}</p>
 {info.active&&<button onClick={message}>Написать сообщение</button>}
 {info.manage&&<button disabled={busy} className="danger" onClick={async()=>{
  if(!window.confirm((info.active?"Заблокировать ":"Разблокировать ")+info.name+"?"))return
  setBusy(true)
  try{await api(path,{active:info.active?"0":"1"});await changed()}
  catch(e){setNotice((e as Error).message)}finally{setBusy(false)}
 }}>{info.active?"Заблокировать":"Разблокировать"}</button>}
 {info.manage&&<form onSubmit={async e=>{
  e.preventDefault();setBusy(true);setNotice("")
  try{setInfo(await api(path,{staff:info.staff?"1":"0",rights:info.rights.join(",")}));setNotice("Права сохранены")}
  catch(e){setNotice((e as Error).message)}finally{setBusy(false)}
 }}>
 <h2>Права доступа</h2>
 <label><input type="checkbox" disabled={busy} checked={info.staff} onChange={e=>change({staff:e.target.checked})}/>Вход в админку</label>
 <small>ЛИЧНЫЕ РАЗРЕШЕНИЯ</small>
 {Object.entries(permissionNames).map(([key,title])=><label key={key}>
 <input type="checkbox" disabled={busy} checked={info.rights.includes(key)} onChange={e=>{
  const selected=new Set(info.rights)
  if(e.target.checked)selected.add(key)
  else selected.delete(key)
  change({rights:[...selected]})
 }}/>{title}{info.inherited.includes(key)&&<span>Есть от группы</span>}</label>)}
 {!info.staff&&<p>Права действуют на сайте. Вход в админку Django отключён.</p>}
 {info.rights.includes("delete_game")&&<p>При удалении игры с сайта удалятся и связанные отзывы и записи библиотек.</p>}
 <button className="primary" disabled={busy}>{busy?"Сохранение…":"Сохранить права"}</button>
 <div role="status">{notice}</div>
 </form>}
 </div>
}

function GameEditor({game,genres,saved}:{game:Game|null,genres:Named[],saved:()=>Promise<void>}){
 const [busy,setBusy]=useState(false),[error,setError]=useState("")
 return <form className="gameEditor" onSubmit={async e=>{
  e.preventDefault()
  const data=new FormData(e.currentTarget)
  setBusy(true);setError("")
  try{await api(game?"manage/game/"+game.id+"/edit":"manage/add",data);await saved()}
  catch(e){setError((e as Error).message)}finally{setBusy(false)}
 }}>
 <h2>{game?"Изменить игру":"Добавить игру"}</h2>
 <label>Название<input name="title" required maxLength={200} defaultValue={game?.title}/></label>
 <label>Жанр<select name="genre" required defaultValue={game?.genreId??""}>
 <option value="" disabled>Выберите жанр</option>
 {genres.map(item=><option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
 <label>Цена в долларах<input type="number" step="0.01" min="0" max="9999999.99" name="price" required defaultValue={game?.price??"0"}/></label>
 <label>Дата выхода<input type="date" name="release_date" defaultValue={game?.date||""}/></label>
 <label>Описание<textarea name="description" defaultValue={game?.description}/></label>
 <label>Обложка · JPG, PNG или WebP до 8 МБ<input name="cover" type="file" accept="image/jpeg,image/png,image/webp"/></label>
 {game?.cover&&<p>Оставьте поле пустым, чтобы сохранить текущую обложку.</p>}
 {error&&<p role="alert">{error}</p>}
 <button className="primary" disabled={busy}>{busy?"Сохранение…":game?"Сохранить изменения":"Добавить игру"}</button>
 </form>
}

type LibraryRecord={id:number,user__username:string,game__title:string}
function Records({refresh}:{refresh:()=>Promise<void>}){
 const [items,setItems]=useState<LibraryRecord[]>([]),[error,setError]=useState("")
 useEffect(()=>{api("manage/records").then(data=>setItems(data.records)).catch(e=>setError(e.message))},[])
 return <><h3>Записи библиотек · {items.length}</h3>
 {error&&<p role="alert">{error}</p>}
 {items.map(item=><div className="box row" key={item.id}>
 <b>{item.user__username} · {item.game__title}</b>
 <button className="danger" onClick={async()=>{
  if(!window.confirm("Убрать «"+item.game__title+"» из библиотеки и избранного пользователя "+item.user__username+"?"))return
  try{await api("manage/records/"+item.id+"/remove",{});setItems(prev=>prev.filter(x=>x.id!==item.id));await refresh()}
  catch(e){setError((e as Error).message)}
 }}>Удалить запись</button></div>)}</>
}

