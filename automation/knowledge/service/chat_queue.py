"""Bounded, cancellable single-model queue. No prompts or credentials are recorded."""
import asyncio
from contextlib import asynccontextmanager

class ChatQueueFull(Exception):pass
class ChatQueueTimeout(Exception):pass

class ChatQueue:
 def __init__(self,max_pending=4,wait_seconds=240,on_state=None):
  self._semaphore=asyncio.Semaphore(1)
  self.pending=0;self.active=0;self.max_pending=max_pending;self.wait_seconds=wait_seconds;self.on_state=on_state
 def _notify(self):
  if self.on_state:self.on_state(self.active,self.pending-self.active)
 @asynccontextmanager
 async def slot(self):
  if self.pending>=self.max_pending:raise ChatQueueFull()
  self.pending+=1;self._notify();acquired=False
  try:
   try:
    await asyncio.wait_for(self._semaphore.acquire(),timeout=self.wait_seconds)
   except TimeoutError:raise ChatQueueTimeout() from None
   acquired=True;self.active=1;self._notify()
   yield
  finally:
   if acquired:self.active=0;self._semaphore.release()
   self.pending-=1;self._notify()
