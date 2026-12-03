import {expect,test,type Page} from '@playwright/test';
const now='2026-12-02T00:00:00Z';
async function fixture(page:Page,role:'staff'|'manager') {
  const searches:string[]=[];const submissions:Record<string,string>[]=[];
  await page.route('**/api/v1/**',async route=>{
    const req=route.request();const url=new URL(req.url());const path=url.pathname.replace('/api/v1','');
    if(path==='/auth/me')return route.fulfill({json:{user:{id:'7',name:'Fixture',email:'fixture@example.com',role,role_label:role},csrf_token:null}});
    if(path==='/auth/csrf')return route.fulfill({json:{csrf_token:'fixture'}});
    if(path.endsWith('/messages/internal-unread'))return route.fulfill({json:{available:true,total:0,items:[]}});
    if(path==='/staff/customers'){
      const search=url.searchParams.get('search')!;searches.push(search);
      if(search==='cu'){await new Promise(resolve=>setTimeout(resolve,700));return route.fulfill({json:[{id:'10',name:'Kết quả cũ',email:'old@example.com'}]}).catch(()=>{});}
      return route.fulfill({json:[{id:'22',name:'Khách được chọn',email:'selected@example.com'},{id:'23',name:'Khách khác',email:'other@example.com'}]});
    }
    if(path==='/staff/tickets'&&req.method()==='POST'){submissions.push(req.postDataJSON());return route.fulfill({json:{id:'99',message:'Đã lập phiếu'}});}
    if(path==='/staff/attachment-policy')return route.fulfill({json:{extensions:['.png'],max_bytes:5242880}});
    if(path==='/staff/ticket-types'||path==='/staff/priorities')return route.fulfill({json:[{id:'1',name:'Lựa chọn thử'}]});
    if(path==='/manager/groups')return route.fulfill({json:{items:[{id:'1',name:'Nhóm thử',active:true}],total:1,page:1,page_size:20}});
    if(path==='/manager/groups/1/eligible-employees')return route.fulfill({json:[{id:'8',name:'Nhân viên đích',workload:1}]});
    if(path==='/manager/tickets/1')return route.fulfill({json:{id:'1',title:'Phiếu thử',description:'Nội dung',status:'DANG_XU_LY',status_label:'Đang xử lý',
      group_id:'1',group_name:'Nhóm thử',assigned_id:'7',assigned_to:'Nhân viên cũ',customer:{id:'22',name:'Khách thử'},
      assignments:[],history:[],updated_at:now,escalations:[{id:'5',status:'CHO_XU_LY',requester:'Nhân viên cũ',reason:'Lý do khẩn cần ẩn trong popup',created_at:now}]}});
    if(path.endsWith('/conversation'))return route.fulfill({json:{messages:[],events:[],attachments:[],status:'DANG_XU_LY',can_view_internal:true,can_send:false,has_older:false,has_more:false}});
    return route.fulfill({status:404,json:{detail:'Ngoài phạm vi fixture'}});
  });return {searches,submissions};
}

test('autocomplete uses real selected ID, cancels stale search, keyboard and themes',async({page})=>{
  const f=await fixture(page,'staff');await page.goto('/staff/new');
  await expect(page.getByRole('heading',{name:'Tìm khách hàng',exact:true})).toHaveCount(0);
  const input=page.getByRole('combobox',{name:'Khách hàng',exact:true});
  const submit=page.getByRole('button',{name:'Lập phiếu mới',exact:true});
  await expect(submit).toBeDisabled();await input.fill('a');await page.waitForTimeout(350);expect(f.searches).toEqual([]);
  await input.fill('cu');await expect.poll(()=>f.searches.includes('cu')).toBe(true);
  await input.fill('kh');await expect(page.getByRole('option',{name:/Khách được chọn/})).toBeVisible();
  await page.waitForTimeout(750);await expect(page.getByRole('option',{name:/Kết quả cũ/})).toHaveCount(0);
  await input.press('ArrowDown');await input.press('Enter');
  await expect(page.getByText('Đã chọn:',{exact:false})).toContainText('#22');
  await input.fill('mới');await expect(submit).toBeDisabled();
  await expect(page.getByRole('option',{name:/Khách được chọn/})).toBeVisible();
  await input.press('Escape');await expect(page.getByRole('listbox')).not.toBeVisible();
  await input.press('ArrowDown');await page.getByRole('option',{name:/Khách được chọn/}).click();
  await page.getByLabel('Tiêu đề',{exact:true}).fill('Yêu cầu thử');await page.getByLabel('Mô tả chi tiết',{exact:true}).fill('Nội dung thử');
  await page.getByRole('combobox',{name:'Loại hỗ trợ',exact:true}).selectOption('1');await page.getByRole('combobox',{name:'Mức ưu tiên',exact:true}).selectOption('1');
  for(const theme of ['light','dark']){
    await page.getByRole('combobox',{name:'Giao diện',exact:true}).selectOption(theme);
    await expect(input).toHaveCSS('background-color',theme==='light'?'rgb(255, 255, 255)':'rgb(21, 40, 45)');
  }
  await submit.click();await expect(page.getByRole('heading',{name:'Đã ghi nhận yêu cầu',exact:true})).toBeVisible();
  expect(f.submissions).toHaveLength(1);expect(f.submissions[0].customer_id).toBe('22');
});

test('assignment dialog removes yellow summary and preserves controls',async({page})=>{
  await fixture(page,'manager');await page.goto('/manager/tickets/1');
  await page.getByRole('button',{name:/Phân công lại/}).first().click();
  const dialog=page.getByRole('dialog',{name:'Phân công lại phiếu',exact:true});await expect(dialog).toBeVisible();
  await expect(dialog.locator('.notice')).toHaveCount(0);await expect(dialog).not.toContainText('Lý do khẩn cần ẩn trong popup');
  await expect(dialog).toContainText('#HT-1');await expect(dialog).toContainText('Nhân viên cũ');
  await dialog.getByLabel('Xử lý yêu cầu điều phối').selectOption('reject');
  await expect(dialog.getByRole('button',{name:'Xác nhận từ chối điều phối'})).toBeEnabled();
  await dialog.getByLabel('Xử lý yêu cầu điều phối').selectOption('assign');
  await dialog.getByLabel('Phương án nhận phiếu').selectOption('8');
  await expect(dialog.getByRole('button',{name:'Xác nhận phân công lại'})).toBeEnabled();
  await dialog.getByRole('button',{name:'Hủy',exact:true}).click();await expect(dialog).not.toBeVisible();
});
