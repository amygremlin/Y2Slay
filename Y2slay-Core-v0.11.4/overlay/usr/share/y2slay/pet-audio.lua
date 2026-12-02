-- Same LOVE audio worker/mixer as music; no separate device owner.
local M={};function M.new(run,root,backend)
 local self={run=run,root=root,backend=backend,cry=nil,last=0,elapsed=0}
 function self:gain(v) return self.cry and v*.35 or v end
 function self:stop()
  if self.cry then pcall(self.cry.stop,self.cry);pcall(self.cry.release,self.cry);self.cry=nil;self.elapsed=0;self.backend.restore() end
 end
 function self:close() self:stop();if self.run then os.remove(self.run..'/audio-heartbeat.txt') end end
 function self:update(dt,now)
  if not self.run then return end
  self.beat=(self.beat or 5)+dt
  if self.beat>=5 then
   self.beat=0;local f=io.open('/proc/uptime');local up=f and tonumber((f:read('*l') or ''):match('^([%d%.]+)'));if f then f:close() end
   if up then local out=io.open(self.run..'/audio-heartbeat.tmp','w');if out then out:write(math.floor(up),'\n');out:close();os.rename(self.run..'/audio-heartbeat.tmp',self.run..'/audio-heartbeat.txt') end end
  end
  if self.cry then self.elapsed=self.elapsed+dt;local ok,p=pcall(self.cry.isPlaying,self.cry);if not ok or not p or self.elapsed>5 then self:stop() end end
  self.check=(self.check or .25)+dt
  if not self.cry and self.check<.25 then return end
  self.check=0
  -- No pending event: avoid reading the manual clock anchor and uptime.
  local f=io.open(self.run..'/attention.txt','r');if not f then self:stop();return end;local l=f:read('*l') or '';f:close();local seq,id,expiry=l:match('^(%d+) (%d+) (%d+)$');seq,id,expiry=tonumber(seq),tonumber(id),tonumber(expiry)
  if not seq or not id or id<1 or id>1025 or not expiry then self:stop();return end
  -- Already consumed, with no playing cry: no expiry or anchor work needed.
  if not self.cry and seq<=self.last then return end
  local cf=io.open(self.run..'/clock.txt','r')
  if cf then
   local line=cf:read('*l') or '';cf:close();local utc,stamp=line:match('^(%d+) ([%d%.]+)$');utc,stamp=tonumber(utc),tonumber(stamp)
   local uf=io.open('/proc/uptime','r');local up=uf and tonumber((uf:read('*l') or ''):match('^([%d%.]+)'));if uf then uf:close() end
   if not utc or not stamp or not up or up<stamp or up-stamp>45 then self:stop();return end
   now=utc+math.floor(up-stamp)
  end
  if type(now)=='function' then now=now() end
  if now>=expiry or expiry-now>15 then self:stop();return end
  if seq<=self.last then return end;local played=io.open(self.run..'/played','r');if played then local n=tonumber(played:read('*l')) or 0;played:close();self.last=math.max(self.last,n);if seq<=self.last then return end end
  self.last=seq;local out=io.open(self.run..'/played.tmp','w');if not out then return end;out:write(seq,'\n');out:close();if not os.rename(self.run..'/played.tmp',self.run..'/played') then return end
  self:stop();local file=io.open(self.root..'/PokemonPet/art/cries/'..id..'.ogg','rb');if not file then return end;local b=file:read(262145);file:close();if #b>262144 then return end
  local ok,s=pcall(self.backend.open,b);if not ok or not s then return end
  self.cry=s;self.elapsed=0;local good,started=pcall(function()s:setVolume(.55);self.backend.restore();return s:play() end);if not good or started==false then self:stop() end
 end
 return self
end
return M
