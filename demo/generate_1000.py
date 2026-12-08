"""Generate a reproducible synthetic marketplace demo dataset, not real reviews."""
import csv
import random
from datetime import date, timedelta
from pathlib import Path

rng = random.Random(42)
products = [
    ('H100','Aurora Headphones','electronics','Aurora',['ТехноДом','ГородЭлектро','УмныйДом']),
    ('L500','Vertex Laptop','electronics','Vertex',['ТехноДом','ГородЭлектро']),
    ('P110','Aurora Phone','electronics','Aurora',['ГородЭлектро','ТехноДом']),
    ('V200','Nova Robot Vacuum','appliances','Nova',['УмныйДом','ДомПлюс']),
    ('K600','Polar Kettle','appliances','Polar',['ДомПлюс','УмныйДом']),
    ('B800','Polar Blender','appliances','Polar',['ДомПлюс','УмныйДом']),
    ('J300','Northwind Jacket','clothing','Northwind',['СтильМаркет','МодаЛайн']),
    ('S400','Linen Shirt','clothing','Northwind',['СтильМаркет','МодаЛайн']),
    ('D700','Everyday Jeans','clothing','Everyday',['СтильМаркет','МодаЛайн']),
]
phrases = {
 'electronics': {
  'positive':['The sound is clear and the battery lasts a long time','The screen is bright and the device works well','Easy to set up and the performance is excellent','Good quality and reliable connection','The charger works and the battery lasts all day'],
  'negative':['The battery stopped working after a few weeks','The charger gets hot and the device will not charge','The screen has dead pixels and looks defective','The speaker is broken and the sound is distorted','The cable was missing from the package','The connection keeps disconnecting during use'],
  'neutral':['The screen is acceptable but the battery life is average','The device works but setup took longer than expected','Sound is fine although the controls feel awkward']},
 'appliances': {
  'positive':['The machine works quietly and is easy to use','Good cleaning performance and a reliable motor','The appliance works well and is simple to clean','It heats quickly and the controls are easy to use','Good suction and the filter is easy to change'],
  'negative':['The motor stopped working after a short time','The appliance makes a loud noise and the power is weak','The filter was missing from the package','The machine is leaking and the switch is broken','The heating element stopped working unexpectedly','Poor suction and the motor gets hot'],
  'neutral':['It works but the noise level is noticeable','Average cleaning performance and a small container','The appliance is usable but the instructions are unclear']},
 'clothing': {
  'positive':['The fabric is soft and the size fits perfectly','Comfortable fit and the seams are well made','The material feels good and the colour matches the picture','Great fit and sturdy zipper','Good quality fabric and accurate size chart'],
  'negative':['The item runs small and the zipper broke','The seam came apart and loose threads appeared','The fabric is thin and see-through','The colour faded after washing and the fabric started pilling','The item shrank after washing and is too small','The size runs large and the sleeves are too long'],
  'neutral':['The size is acceptable but the fabric feels thin','The colour is fine but the fit is a little loose','Average material and the length could be better']},
}
positive_extra=['I use it regularly.','It arrived in good condition.','I would buy it again.','The price feels reasonable.','I am happy with the purchase.','It was easy to use from the start.','Overall a good purchase.','It met my expectations.']
negative_extra=['I expected better quality.','I will request a return.','This was disappointing.','The description should be clearer.','Customer support should check this issue.','It did not meet my expectations.','I noticed this after normal use.','The product needs improvement.']
neutral_extra=['It is acceptable for the price.','There are advantages and disadvantages.','I have mixed feelings about this purchase.','It could be improved.','The result is average overall.']
fields=['seller','product_id','product','category','brand','text','rating','date','verified_purchase','account_days','reviews_total']
rows=[]
for index in range(1000):
    product_id, product, category, brand, sellers = products[index % len(products)]
    seller = rng.choice(sellers)
    mood = rng.choices(['positive','negative','neutral'], weights=[50,35,15])[0]
    first = rng.choice(phrases[category][mood])
    extra = rng.choice({'positive':positive_extra,'negative':negative_extra,'neutral':neutral_extra}[mood])
    text = first + '. ' + extra
    rating = rng.choice({'positive':[4,5,5], 'negative':[1,1,2], 'neutral':[3,3,4]}[mood])
    if index % 109 == 0:
        text += ' Contact me at demo@example.com.'
    verified = rng.random() > .12
    days = rng.randint(0,5) if not verified and index % 4 == 0 else rng.randint(8,1000)
    count = 1 if days < 7 else rng.randint(2,80)
    rows.append([seller,product_id,product,category,brand,text,rating,(date(2026,9,1)+timedelta(days=rng.randint(0,90))).isoformat(),str(verified).lower(),days,count])
rng.shuffle(rows)
target=Path(__file__).with_name('marketplace_1000.csv')
with target.open('w',encoding='utf-8-sig',newline='') as out:
    writer=csv.writer(out)
    writer.writerow(fields)
    writer.writerows(rows)
print(f'{target}: {len(rows)} synthetic reviews')
