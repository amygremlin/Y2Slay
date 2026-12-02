-- Adapter only. Journey and the original codec remain unchanged.
local J=require('pet.journey');local S=require('pet.store');local U
local state,candidate,ui,clockPrompt=nil,nil,nil,false
local modernClock=false
local function json(v)
 local t=type(v);if t=='nil' then return 'null' elseif t=='boolean' or t=='number' then return tostring(v) elseif t=='string' then return '"'..v:gsub('[%z\1-\31\\"]',function(c) return string.format('\\u%04x',c:byte()) end)..'"' end
 local n,max,arr=0,0,true;for k in pairs(v) do n=n+1;if type(k)~='number' or k<1 or k%1~=0 then arr=false else max=math.max(max,k) end end
 local a={};if arr and n==max and n>0 then for i=1,n do a[i]=json(v[i]) end;return '['..table.concat(a,',')..']' end
 for k,x in pairs(v) do a[#a+1]=json(tostring(k))..':'..json(x) end;return '{'..table.concat(a,',')..'}'
end
function pet_init(blob,seed,utc)
 if blob then state=assert(S.unpack(blob)) else candidate=J.new(seed,utc) end
 return 'ok'
end
function pet_blob() if candidate then local b=S.pack(candidate);assert(S.unpack(b));return b end;return '' end
function pet_validate(blob) assert(S.unpack(blob));return 'ok' end
function pet_accept() if candidate then state=candidate;candidate=nil end;return 'ok' end
function pet_dispatch(method,p,utc,trusted,t)
 candidate=nil;local result={};local function stage(n) if n and n.revision~=state.revision then candidate=n end end
 local function action(a,args,op)
  local n,e,r,d,elapsed=J.action(state,a,op,args,utc,trusted);stage(n or elapsed);return e,r,d
 end
 local function cancel()
  local s=state.training_session or state.battle_session
  if s then local a=state.training_session and 'training_cancel' or 'battle_cancel';action(a,{session_id=s.id},'core-close-'..state.revision) end
 end
 -- UI time follows the validated live clock, not the last durable event tick.
 -- Keep simulation state and save cadence unchanged while drawing quiet periods.
 local function ui_snapshot(s)
  local v=J.snapshot(s)
  if trusted and v.clock_valid and utc>=s.utc and utc-s.utc<=60 then
   local delta=utc-s.utc;v.utc=utc
   if v.active then
    v.active.age=v.active.age+delta
    if v.active.stage=='egg' then
     v.active.hatch_seconds_remaining=math.max(0,600-v.active.age)
     v.active.warmth_cooldown=math.max(0,(v.active.warmth_cooldown or 0)-delta)
    end
   end
  end
  if modernClock and trusted and v.clock_valid then
   v.local_time=require('pet.daynight').view(utc,(s.timezone_bias or 840)-840)
  end
  return v
 end
 if method=='tick' then stage(J.tick(state,utc,trusted))
 elseif method=='status' then result=J.status(state);local v=J.snapshot(state);result.species_id=v.active and v.active.species_id;result.name=v.active and v.active.name;result.utc=state.utc;result.seq=state.seq
 elseif method=='snapshot' then result=J.snapshot(state)
 elseif method=='events' then local e,err=J.events(state,p.after_seq or 0);result={events=e,error=err,seq=state.seq}
 elseif method=='action' then local e,r,d=action(p.action,p.args or {},p.operation_id);result={error=e,revision=r,duplicate=d}
 elseif method=='confirm_clock' then candidate=assert(J.confirm_clock(state,utc))
 elseif method=='timezone' then local n,e=J.set_timezone(state,p.offset);stage(n);result.error=e
 elseif method=='ui_open' then cancel();U=U or require('pet.ui');ui=U.new();clockPrompt=false;modernClock=pcall(require,'pet.daynight')
 elseif method=='ui_close' then cancel();ui=nil;clockPrompt=false
 elseif method=='ui_frame' then
  assert(ui,'UI_NOT_OPEN');local v=ui_snapshot(state);local a,args=U.expired(ui,v,t)
  if p.key and p.key~='' then
   if not v.clock_valid then
    if modernClock then
     local requested=U.input(ui,v,p.key,t);if requested=='confirm_clock' then result.confirm=true end
    elseif p.key=='a' then if clockPrompt then result.confirm=true;clockPrompt=false else clockPrompt=true end elseif p.key=='b' then clockPrompt=false end
   elseif not a then a,args=U.input(ui,v,p.key,t) end
  end
  if a and a~='confirm_clock' then local e=action(a,args,'ui-'..p.operation_id);U.feedback(ui,a,e,t) end
  local view=ui_snapshot(candidate or state);result.commands=U.draw(ui,view,t)
  result.modern_clock=modernClock;result.fast_redraw=false
  if view.clock_valid and view.expedition then
   for _,cmd in ipairs(result.commands) do if cmd[1]=='I' and cmd[2]:match('^expedition_') and cmd[4]==30 then result.fast_redraw=true;break end end
  end
  if not view.clock_valid and not modernClock then result.commands[#result.commands+1]={'R',8,211,304,28,'e7eff9'};result.commands[#result.commands+1]={'T',160,213,'344563','c',clockPrompt and 'A: confirm / B: cancel' or 'Clock paused. A: review new time'};result.commands[#result.commands+1]={'T',160,225,'344563','c','Uncertain elapsed time is discarded.'} end
 else error('UNKNOWN_METHOD') end
 return json(result)
end
