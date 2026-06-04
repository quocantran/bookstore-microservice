with open('cart-service/app/views.py', encoding='utf-8') as f:
    lines = f.readlines()

new_block = [
    '            total_quantity = sum(item["quantity"] for item in items_data)\n',
    '            return Response({\n',
    '                "success": True,\n',
    '                "items": items_data,\n',
    '                "total_items": len(items_data),\n',
    '                "total_quantity": total_quantity,\n',
    '                "total_amount": total_amount,\n',
    '            })\n',
    '        except Cart.DoesNotExist:\n',
    '            return Response({"success": True, "items": [], "total_items": 0, "total_quantity": 0, "total_amount": 0})\n',
]

# Replace lines 221-233 (0-indexed 220-232)
lines[220:233] = new_block

with open('cart-service/app/views.py', 'w', encoding='utf-8') as f:
    f.writelines(lines)

print('Done.')
for i, l in enumerate(lines[218:232], 219):
    print(i + 1, l.rstrip())
