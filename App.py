import sqlite3
from flask import Flask, render_template, g, request, redirect, url_for, session
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = 'your_super_secret_key'

DATABASE = 'C:/Users/PC 10/Desktop/Ravanes/store.db'  # adjust path if needed


def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
    return db


@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()


@app.before_request
def load_logged_in_user():
    user_id = session.get('user_id')
    if user_id is None:
        g.user = None
    else:
        db = get_db()
        g.user = db.execute('SELECT * FROM users WHERE id = ?', (user_id,)).fetchone()


@app.route('/')
def home():
    db = get_db()
    products = db.execute('SELECT * FROM tbl_products').fetchall()
    return render_template('index.html', products=products)


@app.route('/product/<product_name>', methods=['GET', 'POST'])
def product(product_name):
    db = get_db()
    product_data = db.execute('SELECT * FROM tbl_products WHERE LOWER(name) = LOWER(?)', (product_name,)).fetchone()

    if product_data is None:
        return "<h1>Product not found</h1>", 404

    # Fetching the image dynamically based on what is in the database (product['image'])
    image_filename = product_data['image']  # Assuming product['image'] contains the image filename (like pcase.png)

    if request.method == 'POST':
        if g.user is None:
            return redirect(url_for('login'))

        # Check if product already in user's cart_items
        existing = db.execute(
            'SELECT * FROM cart_items WHERE user_id = ? AND product_id = ?',
            (g.user['id'], product_data['id'])
        ).fetchone()

        if existing:
            db.execute(
                'UPDATE cart_items SET quantity = quantity + 1 WHERE user_id = ? AND product_id = ?',
                (g.user['id'], product_data['id'])
            )
        else:
            db.execute(
                'INSERT INTO cart_items (user_id, product_id, quantity) VALUES (?, ?, ?)',
                (g.user['id'], product_data['id'], 1)
            )
        db.commit()
        return redirect(url_for('cart'))

    # Pass image_filename along with the product data to the template
    return render_template('product.html', product=product_data, image_filename=image_filename)


@app.route('/cart')
def cart():
    if g.user is None:
        return redirect(url_for('login'))
    db = get_db()
    cart_items = db.execute('''
        SELECT ci.quantity, p.*
        FROM cart_items ci
        JOIN tbl_products p ON ci.product_id = p.id
        WHERE ci.user_id = ?
    ''', (g.user['id'],)).fetchall()
    return render_template('cart.html', cart_items=cart_items)


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username'].strip()
        email = request.form['email'].strip()
        password = request.form['password']
        confirm_password = request.form['confirm_password']

        if not username or not email or not password:
            return render_template('register.html', error="Please fill out all fields.")

        if password != confirm_password:
            return render_template('register.html', error="Passwords do not match.")

        db = get_db()
        existing_user = db.execute(
            'SELECT id FROM users WHERE username = ? OR email = ?',
            (username, email)
        ).fetchone()

        if existing_user:
            return render_template('register.html', error="Username or email already taken.")

        password_hash = generate_password_hash(password)
        db.execute(
            'INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)',
            (username, email, password_hash)
        )
        db.commit()
        return redirect(url_for('login'))

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']

        db = get_db()
        user = db.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()

        if user is None or not check_password_hash(user['password_hash'], password):
            return render_template('login.html', error="Invalid username or password.")

        session.clear()
        session['user_id'] = user['id']
        session['username'] = user['username']
        return redirect(url_for('home'))

    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('home'))


if __name__ == '__main__':
    app.run(debug=True)
