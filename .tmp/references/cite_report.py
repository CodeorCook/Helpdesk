from pathlib import Path
from zipfile import ZipFile
from copy import deepcopy
from lxml import etree as E
import re,json,hashlib

SOURCE=Path('nhom09_baocao_temp.docx')
OUTPUT=Path('nhom09_baocao_temp_cited.docx')
W='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
NS={'w':W}
def tag(name):return '{'+W+'}'+name
original_hash=hashlib.sha256(SOURCE.read_bytes()).hexdigest()
with ZipFile(SOURCE) as z:
    root=E.fromstring(z.read('word/document.xml'))
paras=root.xpath('//w:body//w:p',namespaces=NS)
changes=[]
def text(p):return ''.join(p.xpath('.//w:t/text()',namespaces=NS))
def insert(i,offset,addition,reason):
    p=paras[i];before=text(p);position=0
    for node in p.xpath('.//w:t',namespaces=NS):
        value=node.text or ''
        if position<=offset<=position+len(value):
            cut=offset-position;node.text=value[:cut]+addition+value[cut:]
            node.set('{http://www.w3.org/XML/1998/namespace}space','preserve')
            break
        position+=len(value)
    else:raise ValueError('Insertion point missing')
    changes.append(dict(original_paragraph=i,reason=reason,before=before,after=text(p)))
def cite_end(i,n,reason):
    value=text(paras[i]);offset=len(value.rstrip());insert(i,offset,' '+n,reason)
def new_p(value,reference=False):
    p=E.Element(tag('p'));pr=E.SubElement(p,tag('pPr'))
    if reference:
        E.SubElement(pr,tag('ind'),{tag('left'):'420',tag('hanging'):'420'})
        E.SubElement(pr,tag('spacing'),{tag('after'):'120',tag('line'):'276',tag('lineRule'):'auto'})
        E.SubElement(pr,tag('jc'),{tag('val'):'left'})
        E.SubElement(pr,tag('keepLines'))
    else:pr.append(deepcopy(paras[222].find(tag('pPr')).find(tag('ind'))))
    r=E.SubElement(p,tag('r'));rp=E.SubElement(r,tag('rPr'))
    E.SubElement(rp,tag('rFonts'),{tag('ascii'):'Times New Roman',tag('hAnsi'):'Times New Roman',tag('eastAsia'):'Times New Roman',tag('cs'):'Times New Roman'})
    E.SubElement(rp,tag('sz'),{tag('val'):'26'})
    t=E.SubElement(r,tag('t'));t.text=value
    return p

# Two added evidence sentences; preserve all original words/runs in the introduction.
anchor='các yêu cầu bán hàng.'
intro_add=(' Khảo sát năm 2025 của PwC với người tiêu dùng tại Hoa Kỳ ghi nhận 52% đã ngừng sử dụng hoặc mua hàng từ một thương hiệu do trải nghiệm không tốt với sản phẩm/dịch vụ, trong khi 29% nêu nguyên nhân là trải nghiệm khách hàng kém [1].'
 ' Báo cáo State of Service, ấn bản thứ bảy của Salesforce, dựa trên khảo sát 6.500 chuyên gia dịch vụ tại 40 quốc gia, cũng ghi nhận áp lực từ kỳ vọng khách hàng và khối lượng yêu cầu gia tăng, cùng thời gian dành cho công việc hành chính [2].')
insert(222,text(paras[222]).index(anchor)+len(anchor),intro_add,'1.1: hai câu dẫn chứng, giữ phạm vi khảo sát Hoa Kỳ/quốc tế')
cite_end(223,'[3]','1.1: mô hình quản lý phiếu tập trung, không coi là khảo sát doanh nghiệp nội thất thực tế')

lead=('Về cơ sở lý thuyết, Giáo trình phân tích thiết kế hệ thống thông tin của Phan Tấn Tài và cộng sự đề cập đến phân tích hệ thống, mô hình dữ liệu mức quan niệm, thiết kế cơ sở dữ liệu, giao diện và hộp thoại [4].')
paras[254].addnext(new_p(lead))
changes.append(dict(original_paragraph=254,reason='1.3.2: thêm câu giới thiệu phạm vi giáo trình theo tóm tắt thư mục',before=None,after=lead))
for i,n,why in [
    (256,'[3]','1.3.2: nguồn khảo sát Odoo'),
    (284,'[3]','2.1: giới thiệu Helpdesk'),
    (293,'[6]','2.2: tiếp nhận tập trung'),
    (294,'[3]','2.2: nhóm, phân công và ưu tiên'),
    (295,'[5]','2.2: SLA'),
    (296,'[7]','2.2: đánh giá mức hài lòng sau hoàn tất'),
    (298,'[8]','2.2: báo cáo'),
    (311,'[7]','2.4: đánh giá hỗ trợ'),
    (326,'[5]','2.4: cấu hình SLA'),
    (328,'[8]','2.4: báo cáo'),
    (342,'[8]','2.5.3: giám sát, báo cáo và hài lòng'),
]:cite_end(i,n,why)
# Specific sources precede later occurrences in reading order; do not imply guarantees.
insert(286,text(paras[286]).index(' và đảm bảo'),' [5]','2.1: trích tại phần theo dõi tiến độ, không dùng nguồn để bảo chứng không bao giờ vi phạm SLA')
first=text(paras[287]).index('.')+1
insert(287,first,' [6]','2.1: chỉ trích câu mô tả các kênh, không bảo chứng kết luận tuyệt đối không bỏ sót')
data_lead='Các nội dung mô hình dữ liệu mức quan niệm và thiết kế cơ sở dữ liệu thuộc phạm vi kiến thức được giới thiệu trong giáo trình phân tích thiết kế hệ thống thông tin [4].'
paras[2051].addnext(new_p(data_lead))
changes.append(dict(original_paragraph=2051,reason='4.5: nguồn cho phạm vi chủ đề theo tóm tắt thư mục; không gán nguồn cho định nghĩa/sơ đồ chưa kiểm chứng toàn văn',before=None,after=data_lead))

access='03/12/2026'
sources=[
 ('PwC','The loyalty illusion: Why companies think they’re winning when customers are walking away','2025-09-29','https://www.pwc.com/us/en/services/consulting/commercial-excellence/library/2025-customer-experience-survey.html'),
 ('Salesforce Research','State of Service, Seventh Edition','2025','https://www.salesforce.com/en-ca/wp-content/uploads/sites/8/documents/PDF/salesforce-state-of-service-7th-edition-2025-ca.pdf'),
 ('Odoo S.A.','Helpdesk — Odoo 19.0 documentation',None,'https://www.odoo.com/documentation/19.0/applications/services/helpdesk.html'),
 ('Phan Tấn Tài và cộng sự','Giáo trình phân tích thiết kế hệ thống thông tin','2010','https://www.emiclib.com/Item/ItemDetail/1926101'),
 ('Odoo S.A.','Service level agreements (SLA) — Odoo 19.0 documentation',None,'https://www.odoo.com/documentation/19.0/applications/services/helpdesk/overview/sla.html'),
 ('Odoo S.A.','Receiving tickets — Odoo 19.0 documentation',None,'https://www.odoo.com/documentation/19.0/applications/services/helpdesk/overview/receiving_tickets.html'),
 ('Odoo S.A.','Customer ratings — Odoo 19.0 documentation',None,'https://www.odoo.com/documentation/19.0/applications/services/helpdesk/overview/ratings.html'),
 ('Odoo S.A.','Reporting — Odoo 19.0 documentation',None,'https://www.odoo.com/documentation/19.0/applications/services/helpdesk/overview/reports.html'),
]
reference_text=[]
for n,(author,title,date,url) in enumerate(sources,1):
    if n==4:
        value=f'[{n}] {author}, {title}. Cần Thơ: Trường Đại học Cần Thơ, 2010. [Trực tuyến]. Thông tin thư mục: {url}. [Truy cập: {access}].'
    else:
        publisher='PwC' if n==1 else 'Salesforce' if n==2 else 'Odoo'
        date_text=', 29/09/2025' if n==1 else ', 2025' if n==2 else ''
        value=f'[{n}] {author}, “{title},” {publisher}{date_text}. [Trực tuyến]. Có tại: {url}. [Truy cập: {access}].'
    reference_text.append(value)
ref=paras[2511]
for value in reference_text:
    p=new_p(value,True);ref.addnext(p);ref=p
# Remove the empty highlighted placeholder only; retain page/section breaks and appendix.
blank=paras[2512]
if not text(blank) and not blank.xpath('.//w:br|.//w:sectPr|.//w:drawing',namespaces=NS):blank.getparent().remove(blank)

xml=E.tostring(root,xml_declaration=True,encoding='UTF-8',standalone=True)
with ZipFile(SOURCE) as source,ZipFile(OUTPUT,'w') as dest:
    for item in source.infolist():dest.writestr(item,xml if item.filename=='word/document.xml' else source.read(item.filename))
with ZipFile(SOURCE) as a,ZipFile(OUTPUT) as b:
    assert a.namelist()==b.namelist()
    changed=[name for name in a.namelist() if a.read(name)!=b.read(name)]
    assert changed==['word/document.xml'],changed
    rr=E.fromstring(b.read('word/document.xml'))
    for expr in ('//w:tbl','//w:drawing','//w:pict','//w:fldChar','//w:instrText','//w:bookmarkStart','//w:sectPr'):
        assert len(E.fromstring(a.read('word/document.xml')).xpath(expr,namespaces=NS))==len(rr.xpath(expr,namespaces=NS)),expr
    original_p=E.fromstring(a.read('word/document.xml')).xpath('//w:body//w:p',namespaces=NS)
    original_set={E.tostring(p) for i,p in enumerate(original_p) if i not in {c['original_paragraph'] for c in changes if c['before'] is not None} and i!=2512}
    output_set={E.tostring(p) for p in rr.xpath('//w:body//w:p',namespaces=NS)}
    assert original_set.issubset(output_set),'An unrelated paragraph changed'
assert hashlib.sha256(SOURCE.read_bytes()).hexdigest()==original_hash
# Verify order against the final XML, not the order of editing operations.
body_order=[]
for p in rr.xpath('//w:body//w:p',namespaces=NS):
    if text(p)=='TÀI LIỆU THAM KHẢO':break
    body_order.extend(int(n) for n in re.findall(r'\[(\d+)\]',text(p)))
first_order=list(dict.fromkeys(body_order))
assert first_order==list(range(1,9)),first_order
metadata=dict(source_sha256=original_hash,output=str(OUTPUT),sources=sources,changes=changes,
              citation_locations=sum(len(re.findall(r'\[\d+\]',c['after'])) for c in changes),references=reference_text,
              original_media=54,original_tables=48,unchanged_zip_parts=True)
Path('.tmp/references/changes.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2),encoding='utf-8')
print('Saved',OUTPUT,'references',len(sources),'citation markers',metadata['citation_locations'],'only document.xml changed')
