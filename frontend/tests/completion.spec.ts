import {test,expect,type Page} from '@playwright/test';
const now='2026-12-02T00:00:00Z';
async function fixture(page:Page,role:'customer'|'staff'='customer',initial='DA_DONG'){
  let status=initial;let rating:null|{stars:number;comment:string|null;created_at:string}=null;
  const posts:{path:string;body:Record<string,unknown>}[]=[];
  const ticket=()=>({id:'1',title:'Hỗ trợ thử',description:'Nội dung',status,status_label:status==='DA_DONG'?'Đã đóng':status==='DA_GIAI_QUYET'?'Đã giải quyết':'Đang xử lý',
    created_at:now,updated_at:now,closed_at:status==='DA_DONG'?now:null,closed_by_customer:false,
    termination_kind:null,end_reason:null,can_modify:false,assigned_id:'7',assigned_to:'Nhân viên thử',group_id:'1',group_name:'Hỗ trợ',priority:'Cao',
    can_process:status==='DANG_XU_LY',can_complete_legacy:status==='DA_GIAI_QUYET',customer:{id:'9',name:'Khách thử'},escalations:[],escalation_available:true,
    type_id:'1',type_name:'Bảo trì',sla_state:'Đã kết thúc theo dõi',sla_name:'SLA',response_due:now,resolution_due:now,
    messages:[],messages_truncated:false,attachments:[],history:[],rating,can_rate:status==='DA_DONG'&&!rating});
  await page.route('**/api/v1/**',async route=>{
    const req=route.request();const path=new URL(req.url()).pathname.replace('/api/v1','');
    if(path==='/auth/me')return route.fulfill({json:{user:{id:role==='staff'?'7':'9',name:'Fixture',email:'fixture@example.com',role,role_label:role}}});
    if(path==='/auth/csrf')return route.fulfill({json:{csrf_token:'fixture'}});
    if(path.endsWith('/messages/internal-unread'))return route.fulfill({json:{available:true,total:0,items:[]}});
    if(path===`/${role}/tickets/1`)return route.fulfill({json:ticket()});
    if(path==='/staff/tickets/1/status'){
      const body=req.postDataJSON();posts.push({path,body});status='DA_DONG';return route.fulfill({json:ticket()});
    }
    if(path==='/customer/tickets/1/rating'){
      const body=req.postDataJSON();posts.push({path,body});rating={stars:body.stars,comment:body.comment,created_at:now};return route.fulfill({status:201,json:rating});
    }
    if(path==='/customer/reviews')return route.fulfill({json:{items:rating?[{id:'1',title:'Hỗ trợ thử',employee:'Nhân viên thử',employee_source:'history',completed_at:now,stars:rating.stars,comment:rating.comment,rated_at:now}]:[],total:rating?1:0,page:1,page_size:5,completed:1,pending:rating?0:1,reviewed:rating?1:0}});
    if(path.endsWith('/conversation'))return route.fulfill({json:{status,can_send:false,can_view_internal:role==='staff',messages:[],attachments:[],events:[],has_older:false,has_more:false}});
    if(path.endsWith('/attachment-policy'))return route.fulfill({json:{extensions:['.png'],max_bytes:1024}});
    return route.fulfill({json:[]});
  });return {posts};
}

test('staff confirmation closes with one status request; cancellation is read-only',async({page})=>{
  const f=await fixture(page,'staff','DANG_XU_LY');await page.goto('/staff/tickets/1');
  const select=page.getByRole('combobox',{name:'Cập nhật trạng thái',exact:true});
  await select.selectOption('DA_GIAI_QUYET');
  const dialog=page.getByRole('dialog',{name:'Xác nhận hoàn tất phiếu hỗ trợ',exact:true});await expect(dialog).toBeVisible();
  await expect(dialog).toContainText('Khách thử');await expect(dialog).toContainText('Hỗ trợ thử');
  await dialog.getByRole('button',{name:'Hủy',exact:true}).click();expect(f.posts).toHaveLength(0);
  await select.selectOption('DA_GIAI_QUYET');await page.keyboard.press('Escape');expect(f.posts).toHaveLength(0);
  await select.selectOption('DA_GIAI_QUYET');await dialog.getByRole('button',{name:'Xác nhận giải quyết và đóng phiếu',exact:true}).click();
  await expect(dialog).toHaveCount(0);await expect(page.locator('.page-heading')).toContainText('Đã đóng');
  expect(f.posts).toEqual([{path:'/staff/tickets/1/status',body:{status:'DA_GIAI_QUYET',expected_updated_at:now,confirm_complete:true}}]);
});

test('closed ticket prompts rating only; later and Escape do not change status',async({page})=>{
  const f=await fixture(page);await page.goto('/customer/tickets/1');
  const dialog=page.getByRole('dialog',{name:'Đánh giá trải nghiệm hỗ trợ',exact:true});await expect(dialog).toBeVisible();
  await expect(dialog.getByRole('button',{name:'Gửi đánh giá',exact:true})).toBeDisabled();
  await dialog.getByRole('button',{name:'Để sau',exact:true}).click();await expect(dialog).toHaveCount(0);expect(f.posts).toHaveLength(0);
  await page.getByRole('button',{name:'Đánh giá trải nghiệm hỗ trợ',exact:true}).click();await page.keyboard.press('Escape');await expect(dialog).toHaveCount(0);
  await page.getByRole('button',{name:'Đánh giá trải nghiệm hỗ trợ',exact:true}).click();
  await dialog.getByRole('radio',{name:/1 sao:/}).check();await dialog.getByRole('button',{name:'Gửi đánh giá',exact:true}).click();
  await expect(dialog).toHaveCount(0);await expect(page.getByRole('status')).toContainText('Cảm ơn bạn đã đánh giá trải nghiệm hỗ trợ!');
  expect(f.posts).toEqual([{path:'/customer/tickets/1/rating',body:{stars:1,comment:null}}]);
  await expect(page.locator('.page-heading')).toContainText('Đã đóng');
  await page.goto('/customer/reviews');await expect(page.getByLabel('1/5 sao',{exact:true})).toBeVisible();
});

test('legacy resolved ticket is not closed by viewing, staff can explicitly finalize it',async({page})=>{
  const customer=await fixture(page,'customer','DA_GIAI_QUYET');await page.goto('/customer/tickets/1');
  await expect(page.getByText('Phiếu từ quy trình cũ',{exact:false})).toBeVisible();await expect(page.getByRole('dialog')).toHaveCount(0);expect(customer.posts).toHaveLength(0);
  await page.unroute('**/api/v1/**');const staff=await fixture(page,'staff','DA_GIAI_QUYET');await page.goto('/staff/tickets/1');
  await page.getByRole('combobox',{name:'Cập nhật trạng thái',exact:true}).selectOption('DA_GIAI_QUYET');
  await page.getByRole('button',{name:'Xác nhận giải quyết và đóng phiếu',exact:true}).click();
  await expect(page.locator('.page-heading')).toContainText('Đã đóng');expect(staff.posts).toHaveLength(1);
});

test('customer history distinguishes cancellation rejection and normal closure',async({page})=>{
  await fixture(page);
  const base={title:'Phiếu thử',description:'Nội dung',created_at:now,updated_at:now,closed_at:now,assigned_to:null,type_name:'Bảo trì',type_id:'1',priority:'Cao',can_modify:false,closed_by_customer:false,attachments:[],messages:[],history:[],rating:null,can_rate:false};
  const items=[{...base,id:'2',status:'DA_DONG',status_label:'Đã đóng',termination_kind:'TU_CHOI_YEU_CAU',end_reason:'Không thuộc phạm vi'},
    {...base,id:'3',status:'DA_HUY',status_label:'Đã hủy',termination_kind:'KHACH_HANG_HUY',end_reason:'Không cần hỗ trợ nữa'},
    {...base,id:'4',status:'DA_DONG',status_label:'Đã đóng',termination_kind:null,end_reason:null}];
  await page.route('**/api/v1/customer/tickets?*',route=>route.fulfill({json:{items,total:3,page:1,page_size:5}}));
  await page.route('**/api/v1/customer/tickets/2',route=>route.fulfill({json:items[0]}));
  await page.goto('/customer/tickets');
  await expect(page.getByText('Đã đóng – Nhân viên từ chối',{exact:true})).toBeVisible();
  await expect(page.getByText('Đã hủy',{exact:true})).toBeVisible();await expect(page.getByText('Đã đóng',{exact:true})).toBeVisible();
  await expect(page.getByText('Lý do từ chối: Không thuộc phạm vi',{exact:true})).toBeVisible();
  await expect(page.getByText('Lý do hủy: Không cần hỗ trợ nữa',{exact:true})).toBeVisible();
  await expect(page.getByText('Đã đóng – Nhân viên từ chối',{exact:true})).toHaveClass(/staff-status-da_huy/);
  await page.getByRole('link',{name:'Phiếu thử',exact:true}).first().click();
  await expect(page.getByRole('dialog')).toContainText('Lý do từ chối:');
  await expect(page.getByRole('dialog',{name:'Xác nhận kết quả hỗ trợ',exact:true})).toHaveCount(0);
  await expect(page.getByRole('button',{name:'Gửi đánh giá',exact:true})).toHaveCount(0);
});
