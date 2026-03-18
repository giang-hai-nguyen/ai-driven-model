# FLOW_ID: USER_LOGIN_001
Description: login flow success

## STEP 1: LOGIN STAGE
- Target URL: User is at https://automationexercise.com/login
- Action: `fill` | Target: Email Address input | Value: "loc.huynh@agest.vn"
- Action: `fill` | Target: Password input | Value: "1"
- Action: `click` | Target: Login button

## STEP 2: VERIFICATION STAGE
- Target URL: User is at https://automationexercise.com/
- Action: `verify` | Target: Logout link is displayed

# FLOW_ID: PAYMENT_PROCESS_002
Description: Process from login to payment.

## STEP 1: LOGIN STAGE
- Target URL: User is at https://automationexercise.com/login
- Action: `fill` | Target: Email Address input | Value: "loc.huynh@agest.vn"
- Action: `fill` | Target: Password input | Value: "1"
- Action: `click` | Target: Login button

## STEP 2: ADD_TO_CART STAGE
- Target URL: User is at https://automationexercise.com/products
- Action: `click` | Target: Add To Cart link

## STEP 3: CHECKOUT STAGE
- Target URL: User is at https://automationexercise.com/view_cart
- Action: `click` | Target: Proceed To Checkout button
- Action: `click` | Target: Place Order button

## STEP 4: PAYMENT STAGE
- Target URL: User is at https://automationexercise.com/payment
- Action: `fill` | Target: Name on Card input
- Action: `fill` | Target: Card Number input
- Action: `fill` | Target: CVC input
- Action: `fill` | Target: Expiry Month input
- Action: `fill` | Target: Expiry Year input
- Action: `click` | Target: Pay and Confirm Order button

## STEP 5: VERIFICATION STAGE
- Action: `verify` | Target: Order Placed message is displayed