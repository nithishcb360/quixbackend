@configure

Feature: auth api demo

Background: 
   
    * print baseUrl
    * print auth   
    
    
 Scenario:
 
  * def un = auth.payload.username
  * def pw = auth.payload.password
  * header Authorization = call read('classpath:../configurations/basic-auth.js') {username: '#(un)', password: '#(pw)'}
  Given url auth.path	
 	When method POST
  Then status 200
  And print response
  * def token_name = auth.token_key_name
  * def token = response.data[token_name]
  And print token
  