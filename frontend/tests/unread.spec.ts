import {test,expect} from '@playwright/test';

for(const role of ['staff','manager'] as const) test(`${role}: separate channels and durable receipt UI`,async({page})=>{
  const publicRead=new Set<string>();const internalRead=new Set<string>();
  const receipts:{internal:boolean;ids:string[]}[]=[];
  const now='2026-12-01T01:00:00Z';
  const ticket={id:'1',title:'Phiếu kiểm tra hội thoại',description:'Nội dung kiểm tra',status:'DANG_XU_LY',status_label:'Đang xử lý',
    type_id:'1',type_name:'Bảo trì',priority:'Cao',priority_rank:3,priority_id:'1',created_at:now,updated_at:now,
    assigned_id:'7',assigned_to:'Nhân viên',group_id:'1',group_name:'Hỗ trợ',customer:{id:'9',name:'Khách hàng'},
    sla_name:'Chính sách giữ nguyên trên phiếu',sla_state:'Trong hạn',response_due:now,resolution_due:now,
    assignments:[],history:[],can_process:false,routing_warning:null,escalations:[],escalation_available:true};
  const messages=[
    {id:'1',sender_id:'9',sender:'Khách hàng',content:'Tin công khai',internal:false,from_customer:true,created_at:now},
    {id:'2',sender_id:role==='staff'?'8':'7',sender:'Bên nhận',content:'Tin nội bộ',internal:true,created_at:now},
    {id:'3',sender_id:role==='staff'?'7':'8',sender:'Chính mình',content:'Tin tự gửi',internal:true,created_at:now},
  ];
  await page.addInitScript(theme=>localStorage.setItem('helpdesk-theme',theme),role==='staff'?'light':'dark');
  await page.route('**/api/v1/**',async route=>{
    const path=new URL(route.request().url()).pathname.replace('/api/v1','');
    if(path==='/auth/me')return route.fulfill({json:{user:{id:role==='staff'?'7':'8',name:'Kiểm tra',email:'fixture@example.com',role,role_label:role},csrf_token:'fixture'}});
    if(path==='/auth/csrf')return route.fulfill({json:{csrf_token:'fixture'}});
    if(path.endsWith('/messages/internal-unread'))return route.fulfill({json:{available:true,total:internalRead.has('2')?0:1,items:internalRead.has('2')?[]:[{ticket_id:'1',count:1}]}});
    if(path.endsWith('/conversation/internal-read')||path.endsWith('/conversation/read')) {
      const internal=path.endsWith('internal-read');const ids=route.request().postDataJSON().message_ids.map(String);
      receipts.push({internal,ids});ids.forEach((id:string)=>(internal?internalRead:publicRead).add(id));
      return route.fulfill({status:204});
    }
    if(path.endsWith('/conversation'))return route.fulfill({json:{ticket_id:'1',status:'DANG_XU_LY',status_label:'Đang xử lý',assigned_id:'7',assigned_to:'Nhân viên',group_id:'1',
      can_send:true,can_view_internal:true,can_send_internal:true,can_mark_read:role==='staff',messages,events:[],attachments:[],has_older:false,has_more:false}});
    if(path===`/${role}/tickets/1`)return route.fulfill({json:ticket});
    if(path===`/${role}/tickets`)return route.fulfill({json:{items:[{...ticket,unread_customer_messages:publicRead.has('1')?0:1}],total:1,page:1,page_size:5}});
    if(path.endsWith('/attachment-policy'))return route.fulfill({json:{extensions:['.png'],max_bytes:1024}});
    if(path.endsWith('/ticket-types')||path.endsWith('/ticket-statuses')||path.endsWith('/priorities'))return route.fulfill({json:[]});
    if(path.endsWith('/messages')||path.endsWith('/internal-messages'))return route.fulfill({json:{id:'4',message:'Đã gửi'}});
    return route.fulfill({json:[]});
  });
  if(role==='staff') {
    await page.goto('/staff/mine');
    await expect(page.getByLabel('1 tin nhắn chưa đọc từ Khách hàng',{exact:true})).toBeVisible();
    await expect(page.locator('tbody').getByLabel('1 tin nội bộ chưa đọc từ Quản lý',{exact:true})).toBeVisible();
    expect(receipts).toHaveLength(0);
    await page.getByRole('link',{name:'#HT-1 · Phiếu kiểm tra hội thoại',exact:true}).click();
  }else await page.goto('/manager/tickets/1');
  const tab=page.getByRole('tab',{name:/Trao đổi với (Quản lý|Nhân viên)/});
  await expect(tab).toContainText('1');
  await expect(page.locator('.ticket-sla')).toContainText('Chính sách giữ nguyên trên phiếu');
  await expect(page.locator('.ticket-sla')).not.toContainText('Chính thức đã gắn');
  await expect(page.getByText('Tin công khai',{exact:true})).toBeVisible();
  expect(receipts.filter(r=>r.internal)).toHaveLength(0);
  await tab.click();await expect(page.getByText('Tin nội bộ',{exact:true})).toBeVisible();
  await expect.poll(()=>internalRead.has('2')).toBe(true);
  expect(receipts.filter(r=>r.internal).flatMap(r=>r.ids)).toEqual(['2']);
  await expect(tab.locator('.message-unread-badge')).toHaveCount(0);
  await page.reload();await expect(tab.locator('.message-unread-badge')).toHaveCount(0);
  await tab.click();await page.getByLabel('Nội dung trao đổi',{exact:true}).fill('Phản hồi kiểm tra');
  const request=page.waitForRequest(req=>req.method()==='POST'&&new URL(req.url()).pathname.endsWith(role==='staff'?'/messages':'/internal-messages'));
  await page.getByRole('button',{name:'Gửi nội dung',exact:true}).click();
  const sent=await request;if(role==='staff')expect(sent.postDataJSON().internal).toBe(true);
  await expect(page.locator('html')).toHaveAttribute('data-theme',role==='staff'?'light':'dark');
});
