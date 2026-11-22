import { test, expect } from '@playwright/test';

for (const theme of ['light','dark']) test(`customer reviews · ${theme}`, async ({page}, info) => {
  await page.addInitScript(value=>localStorage.setItem('helpdesk-theme',value),theme);
  let rows=Array.from({length:6},(_,i)=>({id:String(900+i),title:`Bảo hành sofa ${i+1}`,type_name:'Bảo hành sản phẩm',employee:'Nhân viên fixture',employee_source:'history',completed_at:'2026-11-20T02:00:00Z',stars:null as number|null,comment:null as string|null,rated_at:null as string|null}));
  let fail=false,posts=0;
  const calls:URL[]=[];
  await page.route('**/api/v1/**',async route=>{
    const req=route.request(),url=new URL(req.url()),path=url.pathname.replace('/api/v1','');
    let result:unknown={};let status=200;
    if(path==='/auth/me')result={user:{id:'7',name:'Khách hàng fixture',email:'fixture@example.invalid',role:'customer',role_label:'Khách hàng'},csrf_token:null};
    else if(path==='/auth/csrf')result={csrf_token:'fixture-csrf'};
    else if(['/customer/ticket-types','/customer/ticket-statuses'].includes(path)) result=[];
    else if(path==='/customer/tickets') result={items:[],total:0,page:1,page_size:5};
    else if(path==='/customer/reviews'){
      calls.push(url);const q=url.searchParams;
      let found=rows.filter(r=>!q.get('search')||r.title.includes(q.get('search')!));
      if(q.get('review_status'))found=found.filter(r=>q.get('review_status')==='pending'?r.stars===null:r.stars!==null);
      if(q.get('stars'))found=found.filter(r=>r.stars===Number(q.get('stars')));
      found.sort((a,b)=>Number(a.stars!==null)-Number(b.stars!==null)||Number(b.id)-Number(a.id));
      const p=Number(q.get('page')||1),size=Number(q.get('page_size')||5);
      result={items:found.slice((p-1)*size,p*size),total:found.length,page:p,page_size:size,completed:rows.length,pending:rows.filter(r=>r.stars===null).length,reviewed:rows.filter(r=>r.stars!==null).length};
    } else if (/^\/customer\/tickets\/\d+$/.test(path)) {
      const r=rows.find(row=>row.id===path.split('/').at(-1))!;
      result={...r,description:'Yêu cầu fixture',type_id:'1',status:'DA_DONG',status_label:'Đã đóng',priority:'Thấp',
        created_at:r.completed_at,updated_at:r.completed_at,closed_at:r.completed_at,assigned_to:r.employee,
        can_modify:false,can_rate:true,closed_by_customer:true,end_reason:null,termination_kind:null,
        messages:[],messages_truncated:false,history:[],attachments:[],rating:r.stars===null?null:{stars:r.stars,comment:r.comment,created_at:r.rated_at}};
    } else if(path.endsWith('/rating') && req.method()==='POST'){
      posts++;const body=req.postDataJSON();
      expect(req.headers()['x-csrf-token']).toBe('fixture-csrf');
      await new Promise(resolve=>setTimeout(resolve,150));
      if(fail){status=409;result={detail:'Dữ liệu đã thay đổi. Vui lòng thử lại.'};}
      else {
        const id=path.split('/')[3];rows=rows.map(r=>r.id===id?{...r,stars:body.stars,comment:body.comment,rated_at:'2026-11-22T03:00:00Z'}:r);
        status=201;result={...body,created_at:'2026-11-22T03:00:00Z'};
      }
    } else throw Error(`Unexpected API: ${path}`);
    await route.fulfill({status,contentType:'application/json',body:JSON.stringify(result)});
  });
  await page.goto('/customer/reviews');
  const nav=page.getByRole('link',{name:/Đánh giá hỗ trợ/});
  await expect(nav.locator('.customer-review-count')).toHaveText('6');
  await expect(page.locator('thead th')).toHaveCount(6);
  await expect(page.locator('tbody tr')).toHaveCount(5);
  await expect(page.locator('tbody button')).toHaveCount(0);
  await expect(page.locator('tbody tr').first().getByText('Đánh giá ngay')).toBeVisible();
  const tableStyle=await page.locator('.customer-review-table').evaluate(table=>({collapse:getComputedStyle(table).borderCollapse,spacing:getComputedStyle(table).borderSpacing}));
  expect(tableStyle.collapse).toBe('collapse');expect(tableStyle.spacing).toBe('0px');
  await page.screenshot({path:`test-results/reviews-pending-${info.project.name}-${theme}.png`,fullPage:true});
  await expect(page.getByText('Hiển thị 1–5 trên tổng 6 phiếu')).toBeVisible();
  await page.getByRole('button',{name:'Sau',exact:true}).click();
  await expect(page.getByText('Hiển thị 6–6 trên tổng 6 phiếu')).toBeVisible();
  const row=page.locator('tbody tr').first();
  await row.focus();await page.keyboard.press('Enter');
  const dialog=page.getByRole('dialog',{name:'Đánh giá hỗ trợ',exact:true});
  await expect(dialog).toBeVisible();
  await expect(dialog.getByRole('button',{name:'Gửi đánh giá'})).toBeDisabled();
  await page.keyboard.press('Escape');await expect(dialog).not.toBeVisible();
  await row.focus();await page.keyboard.press('Space');await expect(dialog).toBeVisible();await dialog.getByRole('button',{name:'Hủy',exact:true}).click();
  await row.click();await dialog.getByRole('button',{name:'Đóng',exact:true}).click();
  await row.click();
  for(const n of [1,2,3,4,5])await dialog.getByRole('radio',{name:new RegExp(`^${n} sao:`)}).check();
  await dialog.getByLabel('Nhận xét của bạn').fill('Hỗ trợ chu đáo');
  fail=true;await dialog.getByRole('button',{name:'Gửi đánh giá'}).click();
  await expect(dialog.getByRole('alert')).toContainText('Dữ liệu đã thay đổi');
  await expect(dialog.getByLabel('Nhận xét của bạn')).toHaveValue('Hỗ trợ chu đáo');
  fail=false;await dialog.getByRole('button',{name:'Gửi đánh giá'}).dblclick();
  await expect(dialog).not.toBeVisible();expect(posts).toBe(2);
  await expect(nav.locator('.customer-review-count')).toHaveText('5');
  await expect(page.getByRole('status').filter({hasText:'Cảm ơn bạn'})).toBeVisible();
  await page.getByRole('row',{name:'#HT-900: Xem đánh giá',exact:true}).click();
  const read=page.getByRole('dialog',{name:'Chi tiết đánh giá',exact:true});
  await expect(read.getByText('Hỗ trợ chu đáo')).toBeVisible();
  await expect(read.getByRole('button',{name:'Gửi đánh giá'})).toHaveCount(0);
  await read.getByRole('link',{name:'Xem chi tiết yêu cầu'}).click();
  await expect(page.getByText('Đánh giá của bạn:',{exact:false})).toBeVisible();
  await expect(page.getByRole('button',{name:'Gửi đánh giá'})).toHaveCount(0);
  await page.keyboard.press('Escape');
  await nav.click();
  await page.getByLabel('Trạng thái đánh giá').selectOption('reviewed');
  await page.getByRole('combobox',{name:'Số sao',exact:true}).selectOption('5');
  await page.getByRole('button',{name:'Lọc dữ liệu'}).click();
  await expect(page.getByText('Hiển thị 1–1 trên tổng 1 phiếu')).toBeVisible();
  expect(calls.some(url=>url.searchParams.get('page_size')==='5' && url.searchParams.get('review_status')==='reviewed')).toBeTruthy();
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy();
  await page.screenshot({path:`test-results/reviews-${info.project.name}-${theme}.png`,fullPage:true});
  rows=[];await page.evaluate(()=>window.dispatchEvent(new Event('customer-reviews-changed')));await page.getByRole('button',{name:'Xóa lọc'}).click();
  await expect(page.getByText('Bạn chưa có phiếu hỗ trợ nào hoàn tất để đánh giá.')).toBeVisible();
  await expect(nav.locator('.customer-review-count')).toHaveCount(0);
  await expect(page.getByText('Hiển thị 0 trên tổng 0 phiếu')).toBeVisible();
});
