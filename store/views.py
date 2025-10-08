from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils.timezone import now, timedelta
from django.core.paginator import Paginator
from django.core.mail import EmailMultiAlternatives
from .forms import AddressForm, FeedbackForm
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.db.models.functions import TruncDay, TruncMonth
import json
import razorpay
from django.conf import settings
from .utils import send_order_confirmation_email
from accounts.models import CustomUser
from accounts.forms import UserRegistrationForm
from .models import ProductCategory, ProductType, Product, Cart, Address, Order, Wishlist, Feedback, ProductMedia, OrderCancel
from django.db.models import Q
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from .models import Product, ProductCategory, ProductType, Cart, Wishlist, Address, Order, ProductMedia
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from .models import Product, ProductCategory, ProductType, Cart, Wishlist, Address, Order, ProductMedia, Feedback
from accounts.models import Vendor
from django.contrib import messages
from .forms import ProductForm, ProductMediaForm
from django.forms import modelformset_factory
from django.db.models import Sum
from django.utils import timezone
from django.forms import modelformset_factory
from django.db.models import Sum, ExpressionWrapper, F, FloatField
from django.db.models.functions import TruncDay, TruncMonth
import django.db.models as models
from datetime import timedelta
import json

# Initialize Razorpay client
razorpay_client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))

# Custom 404 handler
def custom_404(request, exception=None):
    return render(request, "store/404.html", status=404)

# Home page
def index(request):
    top_products = Product.objects.order_by('-actual_price')[:10]
    apple_types = ProductType.objects.filter(name__icontains='Apple')
    apple_products = Product.objects.filter(type__in=apple_types)
    recent_products = Product.objects.exclude(image="").exclude(image__isnull=True).order_by('-created_at')[:9]
    return render(request, 'store/index.html', {
        'top_products': top_products,
        'apple_products': apple_products,
        'recent_products': recent_products
    })
        

def category_context(request):
    return {'categories': ProductCategory.objects.all()}

# Display product types under a category
def category_types(request, category_id):
    category = get_object_or_404(ProductCategory, id=category_id)
    types = ProductType.objects.filter(category=category)
    return render(request, 'store/category_types.html', {'category': category, 'types': types})

# Display products under a product type
def type_products(request, type_id):
    product_type = get_object_or_404(ProductType, id=type_id)
    products = Product.objects.filter(type=product_type)
    paginator = Paginator(products, 12)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    return render(request, 'store/type_products.html', {
        'product_type': product_type,
        'page_obj': page_obj
    })

# Product detail view
def product_detail(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    media_files = ProductMedia.objects.filter(product=product)
    related_products = Product.objects.filter(category=product.category).exclude(id=product.id)[:25]
    can_review = False
    if request.user.is_authenticated:
        can_review = Order.objects.filter(
            user=request.user,
            product=product,
            status="Delivered"
        ).exists()
    total_ratings = Feedback.objects.filter(product=product).count()
    return render(request, 'store/product_detail.html', {
        'product': product,
        'related_products': related_products,
        'total_ratings': total_ratings,
        'can_review': can_review,
        'media_files': media_files,
    })

# Toggle wishlist
@login_required
def toggle_wishlist(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    wishlist_item, created = Wishlist.objects.get_or_create(user=request.user, product=product)
    if created:
        messages.success(request, f"{product.name} has been added to your wishlist.")
    else:
        wishlist_item.delete()
        messages.success(request, f"{product.name} has been removed from your wishlist.")
    return redirect('store:wishlist')

# Display wishlist
@login_required
def wishlist(request):
    wishlist_items = Wishlist.objects.filter(user=request.user)
    return render(request, 'store/wishlist.html', {'wishlist_items': wishlist_items})

# Add to cart
@login_required
def add_to_cart(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    if product.stock_count <= 0:
        messages.error(request, "Product is out of stock.")
        return redirect('store:product_detail', product_id=product.id)
    if request.user.is_authenticated:
        cart_item, created = Cart.objects.get_or_create(
            user=request.user,
            product=product,
            defaults={'quantity': 1}
        )
        if not created:
            if product.stock_count >= cart_item.quantity + 1:
                cart_item.quantity += 1
                cart_item.save()
            else:
                messages.error(request, "Not enough stock available.")
                return redirect('store:product_detail', product_id=product.id)
        messages.success(request, "Product added to cart.")
    return redirect('store:cart')

# Delete from cart
@login_required
def delete_from_cart(request, cart_item_id):
    if request.method == "POST":
        cart_item = get_object_or_404(Cart, id=cart_item_id, user=request.user)
        cart_item.delete()
    return redirect('store:cart')

# Update cart quantity
@login_required
@csrf_exempt
def update_quantity(request, cart_item_id):
    if request.method == "POST":
        cart_item = get_object_or_404(Cart, id=cart_item_id, user=request.user)
        data = json.loads(request.body)
        quantity = data.get('quantity', cart_item.quantity)
        if quantity > 0 and cart_item.product.stock_count >= quantity:
            cart_item.quantity = quantity
            cart_item.save()
            item_total = cart_item.product.discounted_price * cart_item.quantity
            cart_total = sum(
                item.product.discounted_price * item.quantity for item in Cart.objects.filter(user=request.user)
            ) + 40
            return JsonResponse({'item_total': f"{item_total}", 'cart_total': f"{cart_total}"})
        else:
            return JsonResponse({'error': 'Insufficient stock or invalid quantity'}, status=400)
    return JsonResponse({'error': 'Invalid request'}, status=400)

# Cart view
@login_required
def cart(request):
    cart_items = Cart.objects.filter(user=request.user)
    addresses = Address.objects.filter(user=request.user)
    total_price = sum(item.product.discounted_price * item.quantity for item in cart_items) + 40
    return render(request, "store/cart.html", {"cart_items": cart_items, "addresses": addresses, "total_price": total_price})

# Place order
@login_required
def place_order(request):
    if request.method == 'POST':
        address_id = request.POST.get('address')
        payment_method = request.POST.get('payment_method')

        if not address_id:
            messages.error(request, "Please select a valid address.")
            return redirect('store:place_order')

        address = get_object_or_404(Address, id=address_id, user=request.user)
        cart_items = Cart.objects.filter(user=request.user)
        if not cart_items.exists():
            messages.error(request, "Your cart is empty!")
            return redirect('store:cart')

        # Check stock for all cart items
        for item in cart_items:
            if item.product.stock_count < item.quantity:
                messages.error(request, f"Insufficient stock for {item.product.name}.")
                return redirect('store:cart')

        estimated_delivery = now() + timedelta(days=5)
        shipping_fee = 40
        total_price = sum([item.product.discounted_price * item.quantity for item in cart_items])
        grand_total = total_price + shipping_fee

        # Handling COD orders
        if payment_method == "COD":
            order_items = []
            for item in cart_items:
                # Update stock
                item.product.stock_count -= item.quantity
                item.product.save()
                # Create order
                order = Order.objects.create(
                    user=request.user,
                    product=item.product,
                    address=address,
                    quantity=item.quantity,
                    payment_method=payment_method,
                    order_date=now(),
                    status='Ordered',
                    purchase_price=item.product.discounted_price
                )
                order_items.append(order)

            cart_items.delete()
            try:
                if request.user.email:
                    send_order_confirmation_email(request.user, address, order_items, grand_total, payment_method, estimated_delivery)
                else:
                    messages.warning(request, "Order placed successfully, but no email address is set for your account.")
            except Exception as e:
                messages.warning(request, f"Order placed successfully, but failed to send confirmation email: {str(e)}")
            messages.success(request, 'Order placed successfully!')
            return redirect('store:order_placed')

        # Handling Razorpay orders
        elif payment_method == "Razorpay":
            razorpay_order = razorpay_client.order.create({
                "amount": int(grand_total * 100),
                "currency": "INR",
                "payment_capture": "1"
            })
            return JsonResponse({
                "order_id": razorpay_order["id"],
                "amount": grand_total,
                "currency": "INR",
                "key": settings.RAZORPAY_KEY_ID
            })

    return redirect('store:cart')

# Verify Razorpay payment
@login_required
def verify_razorpay_payment(request):
    if request.method == "POST":
        razorpay_payment_id = request.POST.get("razorpay_payment_id")
        razorpay_order_id = request.POST.get("razorpay_order_id")
        razorpay_signature = request.POST.get("razorpay_signature")

        params_dict = {
            "razorpay_order_id": razorpay_order_id,
            "razorpay_payment_id": razorpay_payment_id,
            "razorpay_signature": razorpay_signature
        }

        try:
            razorpay_client.utility.verify_payment_signature(params_dict)
            user = request.user
            cart_items = Cart.objects.filter(user=user)
            if not cart_items.exists():
                messages.error(request, "Your cart is empty! Payment verification failed.")
                return redirect('store:cart')

            # Check stock for all cart items
            for item in cart_items:
                if item.product.stock_count < item.quantity:
                    messages.error(request, f"Insufficient stock for {item.product.name}.")
                    return redirect('store:cart')

            address = Address.objects.filter(user=user).first()
            estimated_delivery = now() + timedelta(days=5)
            shipping_fee = 40
            total_price = sum([item.product.discounted_price * item.quantity for item in cart_items])
            grand_total = total_price + shipping_fee

            order_items = []
            for item in cart_items:
                # Update stock
                item.product.stock_count -= item.quantity
                item.product.save()
                # Create order
                order = Order.objects.create(
                    user=user,
                    product=item.product,
                    address=address,
                    quantity=item.quantity,
                    payment_method="Razorpay",
                    payment_id=razorpay_payment_id,
                    order_date=now(),
                    status='Ordered',
                    purchase_price=item.product.discounted_price
                )
                order_items.append(order)

            cart_items.delete()
            try:
                if user.email:
                    send_order_confirmation_email(user, address, order_items, grand_total, "Razorpay", estimated_delivery)
                else:
                    messages.warning(request, "Payment successful and order placed, but no email address is set for your account.")
            except Exception as e:
                messages.warning(request, f"Payment successful and order placed, but failed to send confirmation email: {str(e)}")
            messages.success(request, "Payment successful! Order placed.")
            return redirect('store:order_placed')

        except razorpay.errors.SignatureVerificationError:
            messages.error(request, "Payment verification failed!")
            return redirect('store:cart')

    return redirect('store:cart')

# Order placed confirmation
@login_required
def order_placed(request):
    recent_orders = Order.objects.filter(user=request.user).order_by('-order_date')[:5]
    order_date = recent_orders[0].order_date if recent_orders else None
    delivery_date = order_date + timedelta(days=5) if order_date else None
    context = {
        'recent_orders': recent_orders,
        'order_date': order_date.strftime('%d %b %Y') if order_date else '',
        'delivery_date': delivery_date.strftime('%d %b %Y') if delivery_date else '',
    }
    return render(request, 'store/order_placed.html', context)

# Search products
@login_required
def search(request):
    query = request.GET.get('search', '')
    category_filter = request.GET.get('category', '')
    type_filter = request.GET.get('type', '')
    price_filter = request.GET.get('price', '')
    products = Product.objects.all()
    if query:
        products = products.filter(Q(name__icontains=query) | Q(description__icontains=query))
    if category_filter:
        products = products.filter(category_id=category_filter)
    if type_filter:
        if category_filter:
            products = products.filter(type_id=type_filter, type__category_id=category_filter)
        else:
            products = products.filter(type_id=type_filter)
    if price_filter:
        min_price, max_price = map(float, price_filter.split('-'))
        products = products.filter(discounted_price__gte=min_price, discounted_price__lte=max_price)
    categories = ProductCategory.objects.all()
    types = ProductType.objects.filter(category_id=category_filter) if category_filter else ProductType.objects.all()
    return render(request, 'store/search.html', {
        'products': products,
        'categories': categories,
        'types': types,
    })


from django.http import JsonResponse
from django.views.decorators.http import require_GET
from .models import Product, ProductCategory, ProductType
from django.urls import reverse

@require_GET
def search_suggestions(request):
    query = request.GET.get('term', '')
    results = []

    if query:
        # 🔹 1. Match Categories First
        categories = ProductCategory.objects.filter(name__icontains=query)[:5]
        for cat in categories:
            results.append({
                'label': cat.name,
                'url': reverse('store:product_category', args=[cat.id]),  # replace with slug if needed
                'type': 'category'
            })

        # 🔹 2. Match Types Second
        types = ProductType.objects.filter(name__icontains=query)[:5]
        for pt in types:
            results.append({
                'label': pt.name,
                'url': reverse('store:product_type', args=[pt.id]),  # replace with slug if needed
                'type': 'type'
            })

        # 🔹 3. Match Products Last
        products = Product.objects.filter(name__icontains=query)[:5]
        for product in products:
            results.append({
                'label': product.name,
                'url': reverse('store:product_detail', args=[product.id]),
                'type': 'product'
            })

    return JsonResponse(results, safe=False)


def product_type(request, id):
    type = ProductType.objects.get(id=id)
    products = Product.objects.filter(type=type)
    return render(request, 'store/product_type.html', {'products': products, 'type': type})

def product_category(request, id):
    category = ProductCategory.objects.get(id=id)
    products = Product.objects.filter(category=category)
    return render(request, 'store/product_category.html', {'products': products, 'category': category})


# Address management
@login_required
def address_list(request):
    addresses = Address.objects.filter(user=request.user)
    form = AddressForm()
    return render(request, 'store/profile.html', {'addresses': addresses, 'form': form})

@login_required
def add_address(request):
    if request.method == "POST":
        form = AddressForm(request.POST)
        if form.is_valid():
            address = form.save(commit=False)
            address.user = request.user
            address.save()
            return redirect('store:profile')
    else:
        form = AddressForm()
    return render(request, 'store/add_address.html', {'form': form})

@login_required
def update_address(request, pk):
    address = get_object_or_404(Address, pk=pk)
    if request.user != address.user:
        return redirect('store:profile')
    if request.method == "POST":
        form = AddressForm(request.POST, instance=address)
        if form.is_valid():
            form.save()
            return redirect('store:profile')
    else:
        form = AddressForm(instance=address)
    return render(request, 'store/update_address.html', {'form': form})

@login_required
def delete_address(request, pk):
    address = get_object_or_404(Address, pk=pk)
    if request.method == "POST":
        address.delete()
        return redirect('store:profile')
    return render(request, 'store/confirm_delete.html', {'address': address})

# Update profile photo
@login_required
def update_profile_photo(request):
    if request.method == "POST" and request.FILES.get("photo"):
        user = request.user
        user.photo = request.FILES["photo"]
        user.save()
        return JsonResponse({"success": True, "photo_url": user.photo.url})
    return JsonResponse({"success": False, "error": "Invalid request"})

# Orders list
@login_required
def orders_list(request):
    orders = Order.objects.filter(user=request.user).order_by('-order_date')
    paginator = Paginator(orders, 10)
    page_number = request.GET.get('page')
    page_orders = paginator.get_page(page_number)
    return render(request, 'store/orders.html', {'orders': page_orders})

# Order details
@login_required
def order_details(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)
    return render(request, 'store/order_details.html', {'order': order})

# Submit feedback
@login_required
def submit_feedback(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    if request.method == "POST":
        rating = request.POST.get('rating')
        comment = request.POST.get('comment')
        Feedback.objects.create(
            user=request.user,
            product=product,
            rating=rating,
            comment=comment
        )
        return redirect('store:product_detail', product_id=product.id)
    return redirect('store:profile')

# Profile view
@login_required
def profile(request):
    orders = Order.objects.filter(user=request.user).select_related('product__type', 'product__category').order_by('-order_date')
    total_orders = orders.count()
    total_complete_orders = orders.filter(status="Delivered").count()
    wishlist_count = Wishlist.objects.filter(user=request.user).count()
    wishlist_items = Wishlist.objects.filter(user=request.user)
    addresses = Address.objects.filter(user=request.user)
    return render(request, 'store/profile.html', {
        'orders': orders[:25],
        'total_orders': total_orders,
        'total_complete_orders': total_complete_orders,
        'wishlist_count': wishlist_count,
        'addresses': addresses,
        'wishlist_items': wishlist_items
    })

# Confirm order cancellation
@login_required
def confirm_order_cancel(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)
    if request.method == "POST":
        if "confirm" in request.POST:
            cancel_reason = request.POST.get("cancel_reason", "").strip()
            if not cancel_reason:
                messages.error(request, "Please provide a cancellation reason.")
                return render(request, "store/confirm_order_cancel.html", {"order": order})
            OrderCancel.objects.create(order=order, user=request.user, reason=cancel_reason)
            order.product.stock_count += order.quantity
            order.product.save()
            order.status = "Canceled"
            order.save()
            messages.success(request, "Your order has been canceled successfully.")
            return redirect("store:profile")
    return render(request, "store/confirm_order_cancel.html", {"order": order})


# vender moduls


from django.db.models import Count, Case, When
from django.db.models import OuterRef, Subquery
from django.db.models import Sum, Count, Case, When, F, FloatField, ExpressionWrapper, Avg

@login_required
def vendor_dashboard(request):
    if not hasattr(request.user, 'vendor_profile') or not request.user.vendor_profile.is_approved:
        messages.error(request, 'You are not an approved vendor.')
        return redirect('store:index')
    
    vendor = request.user.vendor_profile
    products = Product.objects.filter(vendor=vendor)
    comments = Feedback.objects.filter(product__vendor=vendor).order_by('-created_at')

    # --- Get period filter FIRST ---
    period = request.GET.get('period', 'daily')
    if period not in ['daily', 'monthly']:
        period = 'daily'

    end_date = timezone.now()
    if period == 'daily':
        start_date = end_date - timedelta(days=7)
    else:
        start_date = end_date - timedelta(days=365)

    # Now safe to use start_date & end_date ✅
    orders_in_period = Order.objects.filter(
        product__vendor=vendor,
        order_date__gte=start_date,
        order_date__lte=end_date
    )

    # annotate each product with order-based profit
    product_profits = Order.objects.filter(
        product=OuterRef('pk')
    ).annotate(
        profit_per_order=ExpressionWrapper(
            (F('product__actual_price') - F('product__buying_price')) * F('quantity'),
            output_field=FloatField()
        )
    ).values('product').annotate(
        total_profit=Sum('profit_per_order')
    ).values('total_profit')

    products = products.annotate(
        order_profit=Subquery(product_profits[:1])
    )

    # Revenue (actual price * quantity)
    revenue_data = orders_in_period.aggregate(
        total_revenue=Sum(ExpressionWrapper(
            F('product__actual_price') * F('quantity'),
            output_field=FloatField()
        ))
    )
    total_revenue = revenue_data['total_revenue'] or 0

    # Profit (actual - buying) * quantity
    profit_data = orders_in_period.annotate(
        profit_per_order=ExpressionWrapper(
            (F('product__actual_price') - F('product__buying_price')) * F('quantity'),
            output_field=FloatField()
        )
    ).aggregate(total_profit=Sum('profit_per_order'))
    total_profit = profit_data['total_profit'] or 0

    # Total Orders
    total_orders = orders_in_period.count()

    # Average Rating
    avg_rating_obj = Feedback.objects.filter(product__vendor=vendor).aggregate(
        avg_rating=Avg('rating')
    )
    average_rating = avg_rating_obj['avg_rating'] or 0

    # Get period filter
    period = request.GET.get('period', 'daily')
    if period not in ['daily', 'monthly']:
        period = 'daily'

    # Time range
    end_date = timezone.now()
    if period == 'daily':
        start_date = end_date - timedelta(days=7)
    else:
        start_date = end_date - timedelta(days=365)

    # --- Existing Sales & Revenue Data ---
    if period == 'daily':
        sales_data = Order.objects.filter(
            product__vendor=vendor, order_date__gte=start_date
        ).annotate(date=TruncDay('order_date')).values('date').annotate(
            total_sales=Sum('quantity')
        ).order_by('date')
        sales_data_list = [{'date': item['date'].strftime('%Y-%m-%d'), 'sales': item['total_sales']} for item in sales_data]

        sold_price_data = Order.objects.filter(
            product__vendor=vendor, order_date__gte=start_date
        ).annotate(date=TruncDay('order_date')).values('date').annotate(
            total_sold_price=Sum(ExpressionWrapper(F('quantity') * F('purchase_price'), output_field=FloatField()))
        ).order_by('date')
        sold_price_data_list = [{'date': item['date'].strftime('%Y-%m-%d'), 'sold_price': item['total_sold_price']} for item in sold_price_data]

    else:
        sales_data = Order.objects.filter(
            product__vendor=vendor, order_date__gte=start_date
        ).annotate(date=TruncMonth('order_date')).values('date').annotate(
            total_sales=Sum('quantity')
        ).order_by('date')
        sales_data_list = [{'date': item['date'].strftime('%Y-%m'), 'sales': item['total_sales']} for item in sales_data]

        sold_price_data = Order.objects.filter(
            product__vendor=vendor, order_date__gte=start_date
        ).annotate(date=TruncMonth('order_date')).values('date').annotate(
            total_sold_price=Sum(ExpressionWrapper(F('quantity') * F('purchase_price'), output_field=FloatField()))
        ).order_by('date')
        sold_price_data_list = [{'date': item['date'].strftime('%Y-%m'), 'sold_price': item['total_sold_price']} for item in sold_price_data]

    # --- FIX: Profit should be order-based, not stock-based ---
    order_profits = Order.objects.filter(product__vendor=vendor).annotate(
        profit_per_order=ExpressionWrapper(
            (F('product__actual_price') - F('product__buying_price')) * F('quantity'),
            output_field=FloatField()
        )
    ).aggregate(total_profit=Sum('profit_per_order'))

    total_profit = order_profits['total_profit'] or 0

    # Profit vs Loss chart data (only sold items)
    profit_loss_data = json.dumps([{
        'name': 'Sold Orders',
        'profit': total_profit
    }])

    # Price comparison (based on sold values, not product list)
    comparison_data = Order.objects.filter(product__vendor=vendor).aggregate(
        total_buying=Sum(ExpressionWrapper(F('product__buying_price') * F('quantity'), output_field=FloatField())),
        total_actual=Sum(ExpressionWrapper(F('product__actual_price') * F('quantity'), output_field=FloatField())),
    )
    price_comparison_data = json.dumps([{
        'name': 'Sold Orders',
        'buying_price': comparison_data['total_buying'] or 0,
        'actual_price': comparison_data['total_actual'] or 0,
    }])

    sales_over_time_data = json.dumps(sales_data_list)
    sold_price_over_time_data = json.dumps(sold_price_data_list)

    # --- New Charts ---
    # 1. Top Selling Products
    top_products = Order.objects.filter(product__vendor=vendor).values(
        'product__name'
    ).annotate(total_quantity=Sum('quantity')).order_by('-total_quantity')[:5]
    top_products_data = json.dumps([
        {'name': item['product__name'], 'sales': item['total_quantity']}
        for item in top_products
    ])

    # 2. Stock Levels (use ProductType instead of Product name) -> For Radar Chart
    stock_levels_data = json.dumps([
        {'name': p.type.name, 'stock': p.stock_count}
        for p in products
    ])

    # 3. Feedback Sentiment
    sentiment_data = comments.aggregate(
        positive=Count(Case(When(rating__gte=4, then=1))),
        neutral=Count(Case(When(rating=3, then=1))),
        negative=Count(Case(When(rating__lte=2, then=1))),
    )
    feedback_sentiment_data = json.dumps([
        {'label': 'Positive', 'value': sentiment_data['positive']},
        {'label': 'Neutral', 'value': sentiment_data['neutral']},
        {'label': 'Negative', 'value': sentiment_data['negative']},
    ])
    
        # 4. Category-wise Revenue Contribution (Polar Chart)
    category_revenue = Order.objects.filter(product__vendor=vendor).values(
        'product__type__name'
    ).annotate(
        revenue=Sum(ExpressionWrapper(
            F('product__actual_price') * F('quantity'),
            output_field=FloatField()
        ))
    ).order_by('-revenue')

    category_revenue_data = json.dumps([
        {
            'category': item['product__type__name'],
            'revenue': float(item['revenue'] or 0)
        }
        for item in category_revenue
    ])
    
    return render(request, 'store/vendor_dashboard.html', {
        'vendor': vendor,
        'products': products,
        'comments': comments,
        'total_profit': total_profit,
        'total_revenue': total_revenue,
        'total_orders': total_orders,
        'average_rating': average_rating,
        'price_comparison_data': price_comparison_data,
        'profit_loss_data': profit_loss_data,
        'sales_over_time_data': sales_over_time_data,
        'sold_price_over_time_data': sold_price_over_time_data,
        'top_products_data': top_products_data,
        'stock_levels_data': stock_levels_data,
        'feedback_sentiment_data': feedback_sentiment_data,
        'category_revenue_data': category_revenue_data,
        'period': period,

    })


    
@login_required
def add_product(request):
    if not hasattr(request.user, 'vendor_profile') or not request.user.vendor_profile.is_approved:
        messages.error(request, 'You are not an approved vendor.')
        return redirect('store:index')
    
    MediaFormSet = modelformset_factory(ProductMedia, form=ProductMediaForm, extra=3)
    if request.method == 'POST':
        product_form = ProductForm(request.POST, request.FILES)
        media_formset = MediaFormSet(request.POST, request.FILES, queryset=ProductMedia.objects.none())
        if product_form.is_valid() and media_formset.is_valid():
            product = product_form.save(commit=False)
            product.vendor = request.user.vendor_profile
            product.save()
            for form in media_formset:
                if form.cleaned_data.get('file'):
                    media = form.save(commit=False)
                    media.product = product
                    media.save()
            messages.success(request, 'Product added successfully.')
            return redirect('store:vendor_dashboard')
    else:
        product_form = ProductForm()
        media_formset = MediaFormSet(queryset=ProductMedia.objects.none())
    return render(request, 'store/add_product.html', {'product_form': product_form, 'media_formset': media_formset})

@login_required
def update_product(request, product_id):
    if not hasattr(request.user, 'vendor_profile') or not request.user.vendor_profile.is_approved:
        messages.error(request, 'You are not an approved vendor.')
        return redirect('store:index')
    
    product = get_object_or_404(Product, id=product_id, vendor=request.user.vendor_profile)
    MediaFormSet = modelformset_factory(ProductMedia, form=ProductMediaForm, extra=1)
    if request.method == 'POST':
        product_form = ProductForm(request.POST, request.FILES, instance=product)
        media_formset = MediaFormSet(request.POST, request.FILES, queryset=product.media_files.all())
        if product_form.is_valid() and media_formset.is_valid():
            product_form.save()
            for form in media_formset:
                if form.cleaned_data.get('file'):
                    media = form.save(commit=False)
                    media.product = product
                    media.save()
            messages.success(request, 'Product updated successfully.')
            return redirect('store:vendor_dashboard')
    else:
        product_form = ProductForm(instance=product)
        media_formset = MediaFormSet(queryset=product.media_files.all())
    return render(request, 'store/update_product.html', {'product_form': product_form, 'media_formset': media_formset, 'product': product})

@login_required
def delete_product(request, product_id):
    if not hasattr(request.user, 'vendor_profile') or not request.user.vendor_profile.is_approved:
        messages.error(request, 'You are not an approved vendor.')
        return redirect('store:index')
    
    product = get_object_or_404(Product, id=product_id, vendor=request.user.vendor_profile)
    if request.method == 'POST':
        product.delete()
        messages.success(request, 'Product deleted successfully.')
        return redirect('store:vendor_dashboard')
    return render(request, 'store/delete_product.html', {'product': product})